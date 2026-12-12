import { expect, it } from "vitest"
import { seed } from "@/server/seed"
import { perform } from "@/server/operations"
import { snapshot } from "@/server/decisions"
import { openWorkspace, update } from "@/server/store"

it("keeps an unrelated local identity in each tenant", () => {
  const workspaces = [seed("north"), seed("south")]
  const ids = workspaces.map(
    (w) =>
      perform(w, w.members[0], {
        action: "settings.member",
        payload: { name: "Jordan Quinn", roles: ["Buyer"], active: true },
      }).id,
  )
  expect(ids[0]).not.toBe(ids[1])
})
it("requires enough independent reviewers for a submission", () => {
  const w = seed("north")
  w.policies = [{ name: "Dual", steps: 2, active: true }]
  const o = { ...w.orders[0], author: "linh" }
  expect(() => snapshot(w, o)).toThrow("TOO_FEW")
})
it("prevents removing the only eligible reviewer from an active queue", () => {
  const w = seed("north")
  w.orders[0].author = "linh"
  const lan = w.members.find((m) => m.id === "lan")!
  expect(() =>
    perform(w, w.members[0], { action: "settings.member", payload: { ...lan, active: false } }),
  ).toThrow("TOO_FEW")
  expect(lan.active).toBe(true)
})
it("replays exactly once, checks tenant and revision, and discards invalid writes", () => {
  const { id, session } = openWorkspace()
  const headers = new Headers({
    "x-tenant": "north",
    "x-csrf-token": session.csrf,
    "idempotency-key": "first",
    "if-match": "1",
  })
  const tx = { action: "approval.decide", payload: { id: "PO-1042", decision: "approve" } }
  const receipt = update(id, headers, tx)
  expect(receipt.data?.version).toBe(2)
  expect(update(id, headers, tx).data?.audit).toEqual(receipt.data?.audit)
  expect(() => update(id, headers, { ...tx, payload: { ...tx.payload, id: "PO-1043" } })).toThrow("CONFLICT")
  headers.set("idempotency-key", "second")
  expect(() => update(id, headers, tx)).toThrow("STALE")
  headers.set("x-tenant", "south")
  expect(() => update(id, headers, tx)).toThrow("SESSION")
  expect(openWorkspace(id).data?.version).toBe(2)
})
