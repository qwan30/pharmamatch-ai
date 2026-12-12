import { z } from "zod"
import { check, DomainError } from "@/lib/permissions"
import { roles } from "@/lib/labels"
import type { Role } from "@/lib/model"
import type { Settings } from "./config"
import type { ServiceLogin } from "./session"
import { call, pages } from "./core"

const id = z.uuid(),
  revision = z.int().positive(),
  name = z.string().trim().min(1).max(160)
const roleSet = z.array(z.enum(Object.keys(roles) as [Role, ...Role[]])).min(1)
const versioned = { id, version: revision }
const preferences = z.strictObject({
  name,
  language: z.enum(["en", "vi"]),
  timezone: name,
  tokenLimit: revision,
  concurrency: revision,
})
const policy = z.strictObject({
  name,
  threshold: z.string().regex(/^[1-9][0-9]{0,18}$/),
  approvers: revision,
})
const member = z.object({ ...versioned, userId: id, roles: roleSet, active: z.boolean(), name })
const event = z.object({
  ...versioned,
  action: name,
  entity: name,
  entityId: id,
  actorId: id,
  createdAt: z.iso.datetime({ offset: true }),
  reason: name,
  requestId: name,
  traceId: name,
})
const config = preferences.extend({ ...versioned, demo: z.boolean(), currency: z.literal("VND") })
const policyRecord = policy.extend({ ...versioned, active: z.boolean(), enabledAt: z.string().nullable() })

export async function administer(
  cfg: Settings,
  login: ServiceLogin,
  action: string,
  input: unknown,
  key: string,
) {
  check(login.tenant, "FORBIDDEN", 403)
  const write = async (path: string, body: object, version?: number, method: "POST" | "PATCH" = "POST") =>
    call(cfg, login, path, login.tenant, { body, key, version, method })
  switch (action) {
    case "foundation.settings": {
      const response = z.object({ data: config })
      if (input) {
        const { version, ...body } = preferences.extend({ version: revision }).parse(input)
        const updated = await write("organization/settings", body, version, "PATCH")
        return { settings: response.parse(updated).data }
      }
      return { settings: response.parse(await call(cfg, login, "organization/settings", login.tenant)).data }
    }
    case "foundation.members": {
      if (input) {
        if (typeof input === "object" && "id" in input) {
          const {
            id: target,
            version,
            ...body
          } = z.strictObject({ ...versioned, roles: roleSet, active: z.boolean() }).parse(input)
          await write("members/" + target, body, version, "PATCH")
        } else {
          await write("members", z.strictObject({ email: z.email(), roles: roleSet }).parse(input))
        }
      }
      return { members: (await pages(cfg, login, "members", member)).data }
    }
    case "foundation.policies": {
      if (input) {
        if (typeof input === "object" && "id" in input) {
          const target = z.strictObject(versioned).parse(input)
          await write("approval-policies/" + target.id + "/activate", {}, target.version)
        } else {
          await write("approval-policies", policy.parse(input))
        }
      }
      return { policies: (await pages(cfg, login, "approval-policies", policyRecord)).data }
    }
    case "foundation.audit": {
      check(!input, "INVALID")
      return { events: (await pages(cfg, login, "audit-events", event)).data }
    }
    default:
      throw new DomainError("FORBIDDEN", 403)
  }
}
export type PanelData = Awaited<ReturnType<typeof administer>>
export async function createOrganization(cfg: Settings, login: ServiceLogin, input: unknown, key: string) {
  const body = z.strictObject({ name, slug: z.string().regex(/^[a-z][a-z0-9-]{2,39}$/) }).parse(input)
  const result = await call(cfg, login, "organizations", "", { method: "POST", body, key })
  const saved = z.object({ data: z.object({ id }) }).parse(result)
  return { id: saved.data.id }
}
