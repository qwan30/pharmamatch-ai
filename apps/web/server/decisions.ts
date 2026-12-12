import { z } from "zod"
import { check, find, nextId, requireRole } from "@/lib/permissions"
import type { Workspace, Order, Actor } from "@/lib/model"
import { isParticipant, lotMatches, packUnits, returns, validOrder } from "@/features/purchasing/calculations"

export function validateReviewers(w: Workspace, o: Order, count: number) {
  const candidates = w.members.filter(
    (m) =>
      m.active &&
      m.roles.includes("Approver") &&
      !isParticipant(o, m.id) &&
      !o.steps?.some((s) => s.by === m.id),
  )
  check(candidates.length >= count, "TOO_FEW")
}

export function snapshot(w: Workspace, o: Order) {
  const policy = w.policies?.find((p) => p.active)
  check(policy, "POLICY_REQUIRED")
  validateReviewers(w, o, policy.steps)
  o.steps = [{ title: "Submitted", by: o.author, at: o.submitted }, { title: "Procurement review" }]
  if (policy.steps === 2) o.steps.push({ title: "Final approval" })
}
const schema = z.strictObject({
  id: z.string(),
  decision: z.enum(["approve", "reject"]),
  reason: z.string().trim().max(500).default(""),
})
export function decide(w: Workspace, actor: Actor, payload: unknown) {
  requireRole(actor, "Approver")
  const { id, decision, reason } = schema.parse(payload)
  const by = actor.id,
    at = new Date().toISOString()
  const o = w.orders.find((x) => x.id === id)
  const target = o ?? find(w.stock, id)
  check(target.status === "SUBMITTED", "STALE", 409)
  check(o ? !isParticipant(o, by) : target.author !== by, "SELF_APPROVAL", 403)
  if (o) {
    check(!o.steps?.some((step) => step.by === by), "SELF_APPROVAL", 403)
    const step = o.steps?.find((s) => !s.by)
    check(step, "STALE", 409)
    if (decision === "approve") {
      check(validOrder(w, o), "ORDER_CHANGED", 409)
      Object.assign(step, { by, at })
      if (o.steps?.every((s) => s.by)) o.status = "APPROVED"
    } else {
      check(reason.length > 0, "REASON_REQUIRED")
      o.status = "REJECTED"
    }
    if (o.status !== "SUBMITTED") Object.assign(o, { decidedBy: by, decidedAt: at, reason })
    o.version++
    o.history = [
      ...(o.history ?? []),
      {
        actor: by,
        at,
        status: o.status,
        version: o.version,
        lines: structuredClone(o.lines),
        total: o.total,
        reason,
      },
    ]
  } else {
    const stock = find(w.stock, id)
    check(decision === "approve", "FORBIDDEN", 403)
    const lot = find(w.lots, stock.lotId)
    check(lot.version === stock.lotVersion, "STALE", 409)
    check(
      Number.isSafeInteger(lot.units + stock.delta) && lot.units + stock.delta >= 0 && stock.delta !== 0,
      "BALANCE",
    )
    if (stock.kind === "returns") {
      const r = find(w.receipts, stock.receipt ?? "")
      const order = find(w.orders, r.order)
      const line = order.lines.find((l) => l.sku === r.sku)
      const units = line && packUnits(w, line)
      check(
        units &&
          order.status !== "CLOSED" &&
          r.status === "POSTED" &&
          !r.rejected &&
          lotMatches(lot, r) &&
          stock.delta < 0,
        "RETURN_INVALID",
      )
      check(returns(w, r).reduce((sum, a) => sum - a.delta, 0) <= units * r.qty, "BALANCE")
    }
    lot.units += stock.delta
    lot.version++
    w.movements.unshift({
      id: nextId("MOV", w.movements),
      lotId: lot.id,
      delta: stock.delta,
      created: at,
      actor: by,
      reason: id + " · " + stock.reason,
    })
    Object.assign(stock, { decidedBy: by, decidedAt: at, status: "APPROVED", version: stock.version + 1 })
  }
  return { id }
}
