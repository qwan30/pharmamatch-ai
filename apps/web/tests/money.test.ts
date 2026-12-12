import { expect, it } from "vitest"
import { formatVnd } from "@/lib/design/money"
it("formats integer VND without loss and rejects fractional values", () => {
  expect(formatVnd("999999999000", "vi")).toBe("999.999.999.000 ₫")
  expect(formatVnd("99999999900000001", "en")).toBe("99,999,999,900,000,001 ₫")
  expect(formatVnd(-75000, "en")).toBe("-75,000 ₫")
  expect(() => formatVnd(9007199254740992, "vi")).toThrow("Unsafe")
  expect(() => formatVnd("4.20", "en")).toThrow("Invalid")
})
