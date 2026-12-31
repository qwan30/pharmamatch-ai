import { randomBytes, randomUUID } from "node:crypto"
import { setTimeout as delay } from "node:timers/promises"
import { z } from "zod"
import type { Member, Role, Session, Workspace } from "@/lib/model"
import { managedRoles } from "@/lib/labels"
import { check, DomainError } from "@/lib/permissions"
import type { ServiceLogin } from "./session"
import type { Settings } from "./config"

const id = z.uuid()
const name = z.string().trim().min(1).max(160)
const responseRole = z.union([
  z.enum(managedRoles as [Role, ...Role[]]),
  z.literal("SupplierPortal"),
])
const revision = z.int().positive()
const membership = z.object({
  id,
  name,
  active: z.boolean(),
  permissions: z.array(z.string()),
  roles: z.array(responseRole),
})
const identity = z.object({
  data: z.object({
    actor: z.object({ id, name }),
    memberships: z.array(membership),
  }),
})
const warehouse = z.object({
  id,
  name,
  code: z.string().trim().min(1).max(40),
  location: name,
  active: z.boolean(),
  version: revision,
})
const pageInfo = z.object({
  version: revision,
  has_more: z.boolean().optional(),
  next_cursor: z.string().max(512).nullable().optional(),
})
const warehouseInput = warehouse
  .omit({ id: true, version: true })
  .extend({ id: id.optional(), version: revision.optional() })
  .strict()
type Mutation = {
  method: "POST" | "PATCH" | "DELETE"
  body: object | string
  key: string
  version?: number
}

export async function requestCore(
  cfg: Settings,
  login: ServiceLogin,
  path: string,
  tenant: string,
  write?: Mutation,
) {
  const headers = new Headers({
    authorization: "Bearer " + login.access,
    "x-request-id": cfg.requestId,
    traceparent: "00-" + cfg.traceId + "-" + randomBytes(8).toString("hex") + "-01",
    accept: "application/json",
  })
  if (tenant) headers.set("x-organization-id", tenant)
  if (write) {
    headers.set("content-type", "application/json")
    headers.set("idempotency-key", write.key)
    if (write.version) headers.set("if-match", '"' + write.version + '"')
  }
  const selected = login.tenant
  const init = {
    method: write?.method ?? "GET",
    headers,
    body: write ? (typeof write.body === "string" ? write.body : JSON.stringify(write.body)) : undefined,
    signal: AbortSignal.timeout(path.startsWith("catalog/imports") || path.startsWith("reports/download/") ? 60000 : 7000),
    redirect: "error",
    cache: "no-store",
  } satisfies RequestInit
  for (let attempt = 0; ; attempt++) {
    const result = await fetch(cfg.api + "/api/v1/" + path, init)
    if (attempt >= 3 || result.status !== 429 || result.headers.get("retry-after") !== "1") return result
    await result.body?.cancel()
    await delay(1000, undefined, { signal: init.signal })
    check(login.expires > Date.now() && login.tenant === selected, "FORBIDDEN", 403)
    headers.set("authorization", "Bearer " + login.access)
  }
}
export async function call(
  cfg: Settings,
  login: ServiceLogin,
  path: string,
  tenant: string,
  write?: Mutation,
) {
  const response = await requestCore(cfg, login, path, tenant, write)
  switch (response.status) {
    case 401:
    case 403:
      throw new DomainError("SESSION", response.status)
    case 404:
      throw new DomainError("NOT_FOUND", 404)
    case 409:
    case 412:
      throw new DomainError("STALE", 409)
    case 429:
      throw new DomainError("RATE_LIMIT", 429)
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

export async function profileForTenant(cfg: Settings, login: ServiceLogin) {
  const { data } = parse(identity, await call(cfg, login, "me", login.tenant))
  check(!login.actorId || login.actorId === data.actor.id, "SESSION", 401)
  login.actorId = data.actor.id
  const orgs = data.memberships.filter((m) => m.active)
  const current = orgs.find((m) => m.id === login.tenant)
  check(!login.tenant || current, "SESSION", 403)
  const actor: Member = {
    ...data.actor,
    active: true,
    roles: (current?.roles ?? []) as Role[],
  }
  return { orgs, current, actor }
}
export async function pages<T>(cfg: Settings, login: ServiceLogin, path: string, schema: z.ZodType<T>) {
  let cursor: string | undefined
  const rows: T[] = []
  let version = 1
  const seen = new Set<string>()
  do {
    const pathWithCursor = path + "?limit=100" + (cursor ? "&cursor=" + encodeURIComponent(cursor) : "")
    const page = parse(
      z.object({ data: z.array(schema), meta: pageInfo }),
      await call(cfg, login, pathWithCursor, login.tenant),
    )
    rows.push(...page.data)
    version = page.meta.version
    if (!page.meta.has_more) break
    cursor = page.meta.next_cursor ?? undefined
    check(cursor && !seen.has(cursor) && seen.size < 100, "UNAVAILABLE", 503)
    seen.add(cursor)
  } while (cursor)
  return { data: rows, meta: { version } }
}
export async function view(cfg: Settings, login: ServiceLogin) {
  const { orgs, current, actor } = await profileForTenant(cfg, login)
  const warehouses = current && !current.permissions.includes("portal.submit") ? await pages(cfg, login, "warehouses", warehouse) : null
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
    permissions: current?.permissions ?? [],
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
  const { orgs } = await profileForTenant(cfg, login)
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
  return { ...login, csrf: randomUUID(), tenant: choice.id, portal: orgs.some((m) => m.id === choice.id && m.permissions.includes("portal.submit")) }
}

export async function writeWarehouse(cfg: Settings, login: ServiceLogin, payload: unknown, key: string) {
  const { id: target, version, ...body } = warehouseInput.parse(payload)
  check(login.tenant, "FORBIDDEN", 403)
  if (target) check(version, "PRECONDITION", 428)
  else check(version === undefined, "INVALID")
  const endpoint = target ? "warehouses/" + target : "warehouses"
  const updated = parse(
    z.object({ data: warehouse }),
    await call(cfg, login, endpoint, login.tenant, {
      method: target ? "PATCH" : "POST",
      body,
      key,
      version,
    }),
  )
  check(!target || updated.data.id === target, "UNAVAILABLE", 503)
  return updated.data.id
}
