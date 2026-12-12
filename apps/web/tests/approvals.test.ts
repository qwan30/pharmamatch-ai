import { it, expect } from "vitest"
import { decide } from "@/server/decisions"
import { seed } from "@/server/seed"

it("disallows self approval and unprivileged edits", () => {
  const w = seed("north")
  const order = w.orders.find((o) => o.status === "SUBMITTED")!
  const payload = { id: order.id, decision: "approve", reason: "Reviewed" }
  expect(() => decide(w, { id: order.author, name: "Buyer", roles: ["Approver"] }, payload)).toThrow(
    "SELF_APPROVAL",
  )
  expect(() => decide(w, { id: "other", name: "Other", roles: ["Buyer"] }, payload)).toThrow("FORBIDDEN")
  expect(order.status).toBe("SUBMITTED")
})
it("requires the current snapshot and a reason to reject", () => {
  const w = seed("north")
  const order = w.orders.find((o) => o.status === "SUBMITTED")!
  const actor = w.members[0]
  expect(() => decide(w, actor, { id: order.id, decision: "reject", reason: "" })).toThrow("REASON_REQUIRED")
  decide(w, actor, { id: order.id, decision: "reject", reason: "Pricing mismatch" })
  expect(order.status).toBe("REJECTED")
  expect(() => decide(w, actor, { id: order.id, decision: "approve", reason: "" })).toThrow("STALE")
})
