import { it, expect } from "vitest"
import { openWorkspace, update } from "@/server/store"

it("joins a new organization with a one-use code and no data from the parent tenant", () => {
  const { id, session } = openWorkspace()
  const headers = new Headers({
    "x-tenant": session.tenant,
    "x-csrf-token": session.csrf,
    "idempotency-key": "org",
    "if-match": "1",
  })
  const result = update(id, headers, {
    action: "organization.create",
    payload: { name: "Third Pharmacy", warehouse: "Branch 1", location: "Hue" },
  })
  expect(result.data?.orders).toEqual([])
  expect(result.data?.warehouses[0].name).toBe("Branch 1")
  expect(result.session.orgs).toHaveLength(3)
  headers.set("x-tenant", result.session.tenant)
  headers.set("x-csrf-token", result.session.csrf)
  const invite = update(id, headers, {
    action: "settings.invite",
    payload: { name: "New Buyer", roles: ["Buyer"], active: true },
  })
  expect(invite.data?.members).toHaveLength(1)
  expect(invite.result.invite).toBeTruthy()
  expect(invite.data?.invitations).toBeUndefined()
  const action = { action: "join", payload: { code: invite.result.invite } }
  const next = update(id, headers, action)
  expect(next.session.actor?.name).toBe("New Buyer")
  expect(next.session.orgs).toHaveLength(1)
  headers.set("x-csrf-token", next.session.csrf)
  expect(() => update(id, headers, action)).toThrow("INVITE_INVALID")
})
