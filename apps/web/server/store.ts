import { DatabaseSync } from "node:sqlite"
import { mkdirSync } from "node:fs"
import { join } from "node:path"
import { createHash, randomUUID } from "node:crypto"
import { z } from "zod"
import type { Action, Session, Workspace, Result } from "@/lib/model"
import { check, find } from "@/lib/permissions"
import { seed, tenants } from "./seed"
import { createOrg, redeem } from "./onboarding"
import { perform, project } from "./operations"

type State = { csrf: string; actor: string; tenant: string; workspaces: Workspace[] }
type Stored = { at: number; hash: string; result: Result }
let connection: DatabaseSync | undefined
function database() {
  if (connection) return connection
  const dir = join(process.cwd(), ".pm-data")
  mkdirSync(dir, { recursive: true })
  const db = new DatabaseSync(join(dir, "sandbox.db"))
  db.exec(`PRAGMA busy_timeout = 3000;
 CREATE TABLE IF NOT EXISTS browsers (id TEXT PRIMARY KEY, expires INTEGER, body TEXT);
 CREATE TABLE IF NOT EXISTS actions (id TEXT PRIMARY KEY, browser TEXT REFERENCES browsers(id) ON DELETE CASCADE, body TEXT);`)
  connection = db
  return db
}
function load(db: DatabaseSync, id: string) {
  const row = db.prepare("SELECT body FROM browsers WHERE id=? AND expires>?").get(id, Date.now())
  return row ? (JSON.parse(String(row.body)) as State) : null
}
function save(db: DatabaseSync, id: string, state: State) {
  db.prepare(
    "INSERT INTO browsers VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body,expires=excluded.expires",
  ).run(id, Date.now() + 86400000, JSON.stringify(state))
}
function active(s: State) {
  return find(s.workspaces, s.tenant)
}
function profiles(s: State) {
  return active(s).members.filter((m) => m.active)
}
function view(s: State) {
  const w = active(s)
  const actor = profiles(s).find((m) => m.id === s.actor)
  const base = {
    tenant: w.id,
    csrf: s.csrf,
    demo: true,
    profiles: profiles(s),
    orgs: s.workspaces
      .filter((org) => org.members.some((m) => m.active && m.id === s.actor))
      .map(({ id, name }) => ({ id, name })),
  }
  if (!actor) return { session: { ...base, actor: null }, data: null }
  return { session: { ...base, actor } satisfies Session, data: project(w, actor) }
}
export function openWorkspace(cookie?: string, signIn = false) {
  const db = database()
  let id = cookie
  let s = id ? load(db, id) : null
  if (!s || !id) {
    db.prepare("DELETE FROM browsers WHERE expires<=?").run(Date.now())
    s = {
      actor: signIn || id ? "" : "linh",
      tenant: "north",
      csrf: randomUUID(),
      workspaces: tenants.map((t) => seed(t.id)),
    }
    id = randomUUID()
    save(db, id, s)
  }
  return { id, ...view(s) }
}
export function revision(id: string) {
  const s = load(database(), id)
  return s ? { tenant: s.tenant, actor: s.actor, version: active(s).version } : null
}
export function update(id: string, headers: Headers, input: Action) {
  const db = database()
  db.exec("BEGIN IMMEDIATE")
  try {
    const state = load(db, id)
    check(
      state && state.csrf === headers.get("x-csrf-token") && state.tenant === headers.get("x-tenant"),
      "SESSION",
      401,
    )
    const w = active(state)
    const { action, payload } = input
    let result: Result = {}
    if (action === "organization.create") {
      check(headers.get("if-match") === String(w.version), "STALE", 409)
      const org = createOrg(w, state.actor, payload)
      check(!state.workspaces.some((o) => o.name.toLowerCase() === org.name.toLowerCase()), "CODE_USED")
      state.workspaces.push(org)
      state.tenant = org.id
      state.csrf = randomUUID()
      result = { id: org.id }
    } else if (action === "join") {
      state.actor = redeem(w, payload)
      state.csrf = randomUUID()
    } else if (action === "login" || action === "logout" || action === "select") {
      if (action === "logout") state.actor = ""
      else {
        const data = z.strictObject({ id: z.string() }).parse(payload)
        if (action === "login") state.actor = find(profiles(state), data.id).id
        else {
          const org = find(state.workspaces, data.id)
          check(
            org.members.some((m) => m.active && m.id === state.actor),
            "FORBIDDEN",
            403,
          )
          state.tenant = org.id
        }
      }
      state.csrf = randomUUID()
    } else {
      const actor = profiles(state).find((p) => p.id === state.actor)
      check(actor, "SESSION", 401)
      const key = headers.get("idempotency-key")
      const version = headers.get("if-match")
      check(key && version && key.length <= 128, "PRECONDITION", 428)
      const replayKey = JSON.stringify([id, actor.id, w.id, actor.roles, key])
      const hash = createHash("sha256").update(JSON.stringify(input)).digest("hex")
      const prior = db.prepare("SELECT body FROM actions WHERE id=?").get(replayKey)
      if (prior) {
        const saved = JSON.parse(String(prior.body)) as Stored
        check(hash === saved.hash, "CONFLICT", 409)
        result = saved.result
      } else {
        check(version === String(w.version), "STALE", 409)
        result = perform(w, actor, input)
        if (!result.preview)
          db.prepare("INSERT INTO actions VALUES (?,?,?)").run(
            replayKey,
            id,
            JSON.stringify({ hash, result, at: Date.now() }),
          )
      }
    }
    save(db, id, state)
    const response = { ...view(state), result }
    db.exec("COMMIT")
    return response
  } catch (error) {
    db.exec("ROLLBACK")
    throw error
  }
}
