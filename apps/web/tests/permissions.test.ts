import { it, expect } from "vitest"
import { requireRole } from "../lib/permissions"
it("rejects a buyer on an approver-only operation", () => {
  expect(() => requireRole({ id: "a", name: "Test", roles: ["Buyer"] }, "Approver")).toThrow("FORBIDDEN")
})
