import { randomUUID } from "node:crypto"
import { z } from "zod"
import type { Member, Role, Session, Workspace } from "@/lib/model"
import { roles } from "@/lib/labels"
import { check, DomainError } from "@/lib/permissions"
import type { ServiceLogin } from "./session"
import type { Settings } from "./config"

const id = z.uuid()
const name = z.string().trim().min(1).max(160)
const revision = z.int().positive()
const membership = z.object({
  id,
  name,
  active: z.boolean(),
  roles: z.array(z.enum(Object.keys(roles) as [Role, ...Role[]])),
})
const identity = z.object({
  data: z.object({ actor: z.object({ id, name }), memberships: z.array(membership) }),
})
const warehouse = z.object({
  id,
  name,
  code: z.string().trim().min(1).max(40),
  location: name,
  active: z.boolean(),
  version: revision,
})
const list = z.object({ data: z.array(warehouse), meta: z.object({ version: revision }) })
const warehouseInput = warehouse
  .omit({ id: true, version: true })
  .extend({ id: id.optional(), version: revision.optional() })
  .strict()
type Mutation = { method: "POST" | "PATCH"; body: object; key: string; version?: number }

async function call(cfg: Settings, login: ServiceLogin, path: string, tenant: string, write?: Mutation) {
  const headers = new Headers({
    authorization: "Bearer " + login.access,
    "x-request-id": randomUUID(),
    accept: "application/json",
  })
  if (tenant) headers.set("x-organization-id", tenant)
  if (write) {
    headers.set("content-type", "application/json")
    headers.set("idempotency-key", write.key)
    if (write.version) headers.set("if-match", '"' + write.version + '"')
  }
  const response = await fetch(cfg.api + "/api/v1/" + path, {
    method: write?.method ?? "GET",
    headers,
    body: write ? JSON.stringify(write.body) : undefined,
    signal: AbortSignal.timeout(7000),
    redirect: "error",
    cache: "no-store",
  })
  switch (response.status) {
    case 401:
    case 403:
      throw new DomainError("SESSION", response.status)
    case 404:
      throw new DomainError("NOT_FOUND", 404)
    case 409:
    case 412:
      throw new DomainError("STALE", 409)
    case 400:
    case 422:
      throw new DomainError("INVALID", 422)
    case 428:
      throw new DomainError("PRECONDITION", 428)
  }
  check(response.ok, "UNAVAILABLE", 503)
  return response.json() as Promise<unknown>
}
function parse<T>(schema: z.ZodType<T>, wire: unknown): T {
  const result = schema.safeParse(wire)
  check(result.success, "UNAVAILABLE", 503)
  return result.data
}

export async function profile(cfg: Settings, login: ServiceLogin) {
  const { data } = parse(identity, await call(cfg, login, "me", ""))
  check(!login.actorId || login.actorId === data.actor.id, "SESSION", 401)
  login.actorId = data.actor.id
  const orgs = data.memberships.filter((m) => m.active)
  const current = orgs.find((m) => m.id === login.tenant)
  check(!login.tenant || current, "SESSION", 403)
  const actor: Member = { ...data.actor, active: true, roles: current?.roles ?? [] }
  return { orgs, current, actor }
}
export async function view(cfg: Settings, login: ServiceLogin) {
  const { orgs, current, actor } = await profile(cfg, login)
  const warehouses = current ? parse(list, await call(cfg, login, "warehouses", current.id)) : null
  const session: Session = {
    actor,
    orgs: orgs.map(({ id, name }) => ({ id, name })),
    tenant: login.tenant,
    csrf: login.csrf,
    demo: false,
    profiles: [],
  }
  const data: Workspace = {
    id: login.tenant,
    name: current?.name ?? "",
    members: [actor],
    warehouses: warehouses?.data ?? [],
    version: warehouses?.meta.version ?? 0,
    policy: "",
    products: [],
    suppliers: [],
    offers: [],
    imports: [],
    documents: [],
    orders: [],
    requests: [],
    receipts: [],
    lots: [],
    movements: [],
    stock: [],
    invoices: [],
    threads: [],
    audit: [],
  }
  return { session, data }
}

export async function selectOrg(cfg: Settings, login: ServiceLogin, payload: unknown, key: string) {
  const choice = z.strictObject({ id }).parse(payload)
  const { orgs } = await profile(cfg, login)
  check(
    orgs.some((m) => m.id === choice.id),
    "FORBIDDEN",
    403,
  )
  const path = "organizations/" + choice.id + "/select"
  const result = parse(
    z.object({ data: z.object({ id }) }),
    await call(cfg, login, path, "", { method: "POST", body: {}, key }),
  )
  check(choice.id === result.data.id, "UNAVAILABLE", 503)
  return { ...login, csrf: randomUUID(), tenant: choice.id }
}

export async function writeWarehouse(cfg: Settings, login: ServiceLogin, payload: unknown, key: string) {
  const { id: target, version, ...body } = warehouseInput.parse(payload)
  const { session, data } = await view(cfg, login)
  check(session.tenant && session.actor.roles.includes("Admin"), "FORBIDDEN", 403)
  if (target) {
    check(version, "PRECONDITION", 428)
    check(
      data.warehouses.some((w) => w.id === target),
      "NOT_FOUND",
      404,
    )
  } else check(version === undefined, "INVALID")
  const endpoint = target ? "warehouses/" + target : "warehouses"
  const updated = parse(
    z.object({ data: warehouse }),
    await call(cfg, login, endpoint, session.tenant, {
      method: target ? "PATCH" : "POST",
      body,
      key,
      version,
    }),
  )
  check(!target || updated.data.id === target, "UNAVAILABLE", 503)
  return updated.data.id
}
