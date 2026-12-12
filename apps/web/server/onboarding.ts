import { randomUUID } from "node:crypto"
import { z } from "zod"
import { check, find, nextId, requireRole } from "@/lib/permissions"
import type { Workspace } from "@/lib/model"

const field = z.string().trim().min(2).max(80)
export function createOrg(source: Workspace, actorId: string, payload: unknown): Workspace {
  const actor = find(source.members, actorId)
  check(actor.active, "SESSION", 401)
  requireRole(actor, "Admin")
  const data = z.strictObject({ name: field, warehouse: field, location: field }).parse(payload)
  const id = randomUUID(),
    policy = "Standard review"
  return {
    id,
    name: data.name,
    version: 1,
    members: [{ ...actor, roles: ["Admin"], qualified: false }],
    policy,
    preferences: { locale: source.preferences?.locale ?? "vi", tokens: 32000, concurrency: 2 },
    warehouses: [
      {
        id: randomUUID(),
        name: data.warehouse,
        code: "WH-01",
        location: data.location,
        active: true,
        version: 1,
      },
    ],
    policies: [{ name: policy, active: true, steps: 1 }],
    products: [],
    suppliers: [],
    offers: [],
    imports: [],
    documents: [],
    requests: [],
    orders: [],
    receipts: [],
    lots: [],
    movements: [],
    stock: [],
    invoices: [],
    threads: [],
    audit: [
      {
        id: "EVT-1001",
        time: new Date().toISOString(),
        actor: actorId,
        action: "organization.create",
        target: id,
        reason: "",
      },
    ],
  }
}

export function redeem(w: Workspace, payload: unknown) {
  const { code } = z.strictObject({ code: z.string().trim().min(1).max(80) }).parse(payload)
  const invite = w.invitations?.find((i) => i.code === code && i.expires > Date.now())
  check(invite, "INVITE_INVALID")
  w.members.push(invite.member)
  w.invitations = w.invitations?.filter((i) => i !== invite && i.expires > Date.now())
  w.audit.unshift({
    id: nextId("EVT", w.audit),
    time: new Date().toISOString(),
    actor: invite.member.id,
    action: "member.join",
    target: invite.member.id,
    reason: "",
  })
  w.version++
  return invite.member.id
}
