import { randomUUID } from "node:crypto"
import { validateReviewers } from "./decisions"
import { z } from "zod"
import { managedRoles } from "@/lib/labels"
import { check, find, nextId, requireRole, DomainError } from "@/lib/permissions"
import type { Handler, Role } from "@/lib/model"
const name = z.string().trim().min(2).max(80)
const id = z.string().min(1).max(64)
const roleList = managedRoles as [Role, ...Role[]]
export const handle: Handler = (w, actor, action, payload) => {
  requireRole(actor, "Admin")
  switch (action) {
    case "settings.preferences": {
      const { name: org, ...prefs } = z
        .strictObject({
          name,
          locale: z.enum(["vi", "en"]),
          concurrency: z.int().min(1).max(16),
          tokens: z.int().min(100).max(1000000),
        })
        .parse(payload)
      w.name = org
      w.preferences = prefs
      return { id: w.id }
    }
    case "settings.invite":
    case "settings.member": {
      const data = z
        .strictObject({
          id: id.optional(),
          name,
          qualified: z.boolean().optional(),
          roles: z.array(z.enum(roleList)).min(1).max(roleList.length),
          active: z.boolean(),
        })
        .parse(payload)
      check(data.id !== actor.id, "SELF_MEMBER")
      const member = {
        ...data,
        qualified: data.roles.includes("Reviewer") && !!data.qualified,
        id: data.id ?? randomUUID(),
        roles: [...new Set(data.roles)],
      }
      if (action === "settings.invite") {
        check(!data.id && member.active, "INVALID")
        const code = randomUUID()
        w.invitations = [
          ...(w.invitations ?? []).filter((i) => i.expires > Date.now()),
          { code, member, expires: Date.now() + 1800000 },
        ]
        return { id: member.id, invite: code }
      }
      if (data.id) {
        const old = find(w.members, data.id)
        const members = w.members.map((m) => (m.id === member.id ? member : m))
        for (const o of w.orders.filter((o) => o.status === "SUBMITTED"))
          validateReviewers({ ...w, members }, o, o.steps?.filter((s) => !s.by).length ?? 1)
        check(
          !w.stock.some(
            (s) =>
              s.status === "SUBMITTED" &&
              !members.some((m) => m.active && m.id !== s.author && m.roles.includes("Approver")),
          ),
          "TOO_FEW",
        )
        if (
          !member.active ||
          (old.qualified && !member.qualified) ||
          old.roles.some((r) => !member.roles.includes(r))
        )
          w.threads = w.threads.filter((t) => t.owner !== data.id)
        Object.assign(old, member)
      } else w.members.push(member)
      return { id: member.id }
    }
    case "settings.warehouse": {
      const data = z
        .strictObject({
          id: id.optional(),
          name,
          code: z
            .string()
            .trim()
            .toUpperCase()
            .regex(/^[A-Z0-9-]{2,18}$/),
          location: name,
          active: z.boolean(),
        })
        .parse(payload)
      check(!w.warehouses.some((h) => h.code === data.code && h.id !== data.id), "CODE_USED")
      const existing = data.id ? find(w.warehouses, data.id) : null
      if (existing && !data.active) {
        check(
          w.warehouses.some((h) => h.active && h !== existing) &&
            !w.lots.some((l) => l.warehouse === existing.id && l.units > 0) &&
            !w.orders.some((o) => o.warehouse === existing.id && !["CLOSED", "CANCELLED"].includes(o.status)) &&
            !w.requests.some((r) => r.warehouse === existing.id && ["DRAFT", "OPEN"].includes(r.status)),
          "WAREHOUSE_BUSY",
        )
      }
      const h = {
        ...data,
        id: existing?.id ?? nextId("WH", w.warehouses),
        version: (existing?.version ?? 0) + 1,
      }
      if (existing) Object.assign(existing, h)
      else w.warehouses.push(h)
      return { id: h.id }
    }
    case "settings.policy": {
      const data = z.strictObject({ name, steps: z.int().min(1).max(2) }).parse(payload)
      check(!w.policies?.some((p) => p.name.toLowerCase() === data.name.toLowerCase()), "CODE_USED")
      check(w.members.filter((m) => m.active && m.roles.includes("Approver")).length >= data.steps, "TOO_FEW")
      w.policy = data.name
      w.policies = [{ ...data, active: true }, ...(w.policies ?? []).map((p) => ({ ...p, active: false }))]
      return { id: w.policy }
    }
    default:
      throw new DomainError("NOT_FOUND", 404)
  }
}
