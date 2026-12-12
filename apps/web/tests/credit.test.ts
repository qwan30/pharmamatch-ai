import { it, expect } from "vitest"
import { seed } from "@/server/seed"
import { perform } from "@/server/operations"
import { accepted, billed, canClose, productAt } from "@/features/purchasing/calculations"
import { find } from "@/lib/permissions"
import { createElement } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { AppContext, type App } from "@/lib/app"
import type { Workspace } from "@/lib/model"
import Purchasing from "@/features/purchasing"

function render(w: Workspace, path: string, who = "linh") {
  const actor = find(w.members, who)
  const noop = () => {}
  const value: App = {
    w,
    path,
    actor,
    t: (en) => en,
    locale: "en",
    money: String,
    date: String,
    go: noop,
    act: async () => null,
    pending: false,
    notify: noop,
    can: (...roles) => roles.some((r) => actor.roles.includes(r)),
    reload: noop,
    setLocale: noop,
    switchTenant: async () => {},
    logout: async () => {},
    session: { actor, orgs: [], profiles: w.members, tenant: w.id, demo: true, csrf: "" },
  }
  return renderToStaticMarkup(createElement(AppContext.Provider, { value }, createElement(Purchasing)))
}

function context() {
  const w = seed("north")
  const order = find(w.orders, "PO-1038")
  const invoice = find(w.invoices, "INV-1001")
  const run = (action: string, payload: unknown, member = "mai") =>
    perform(w, find(w.members, member), { action, payload })
  const accept = () => {
    run("purchasing.invoice.reconcile", { id: invoice.id })
    run("purchasing.invoice.accept", { id: invoice.id })
  }
  const sendBack = (units: number) => {
    const { id } = run(
      "purchasing.stock.request",
      {
        receipt: "RCV-1001",
        kind: "returns",
        lotId: "LOT-1001",
        delta: -units,
        reason: "Damaged during transit",
      },
      "nam",
    )
    run("approval.decide", { id, decision: "approve" }, "lan")
    return { id: invoice.id, stock: id, units, reason: "Supplier issued a credit", reference: "CR-112" }
  }
  run("purchasing.invoice.correct", { ...invoice, price: 95000, reason: "Reviewed quote" })
  return { w, order, invoice, run, accept, sendBack }
}
it("reconciles returned units with a linked credit without rewriting accepted amounts", () => {
  const { w, order, invoice, run, accept, sendBack } = context()
  accept()
  expect(canClose(w, order)).toBe(true)
  const credit = sendBack(100)
  expect(canClose(w, order)).toBe(false)
  expect(() => run("purchasing.invoice.credit", credit, "nam")).toThrow("FORBIDDEN")
  expect(() => run("purchasing.invoice.credit", { ...credit, units: 101 })).toThrow("CREDIT_INVALID")
  expect(() => run("purchasing.invoice.credit", { ...credit, reference: invoice.number })).toThrow(
    "INVOICE_DUPLICATE",
  )
  expect(() => run("purchasing.invoice.credit", { ...credit, stock: "STK-OTHER" })).toThrow("CREDIT_INVALID")
  run("purchasing.invoice.credit", { ...credit, units: 30 })
  expect(() => run("purchasing.invoice.credit", { ...credit, units: 70, reference: " cr-112 " })).toThrow(
    "INVOICE_DUPLICATE",
  )
  expect(canClose(w, order)).toBe(false)
  run("purchasing.invoice.credit", { ...credit, units: 70, reference: "CR-113" })
  expect(invoice).toMatchObject({ status: "ACCEPTED", qty: 20, total: 1995000 })
  expect(invoice.credits).toHaveLength(2)
  expect(billed(w, order, invoice.sku)).toBe(19)
  expect(() => run("purchasing.invoice.credit", { ...credit, reference: "CR-114" })).toThrow("CREDIT_INVALID")
  run("purchasing.order.close", { id: order.id }, "minh")
  expect(order.status).toBe("CLOSED")
})
it("resolves a partial-pack return without rounding out base units", () => {
  const { w, order, invoice, run, accept, sendBack } = context()
  const credit = sendBack(31)
  expect(accepted(w, order, order.lines[0])).toBe(19.69)
  run("purchasing.invoice.reconcile", { id: invoice.id })
  expect(invoice.status).toBe("EXCEPTION")
  run("purchasing.invoice.credit", credit)
  expect(() => run("purchasing.invoice.correct", { ...invoice, order: "PO-1039", reason: "switch" })).toThrow(
    "CREDIT_INVALID",
  )
  accept()
  expect(billed(w, order, invoice.sku)).toBe(19.69)
  expect(canClose(w, order)).toBe(true)
})
it("retains quarantine until independent release of the unreturned units", () => {
  const { w, order, invoice, run, sendBack } = context()
  w.lots[0].condition = "QUARANTINED"
  w.receipts[0].condition = "QUARANTINED"
  sendBack(100)
  run("purchasing.invoice.reject", { id: invoice.id, reason: "No approved receipt" })
  expect(canClose(w, order)).toBe(false)
  run("purchasing.receipt.release", { id: "RCV-1001", reason: "Reinspected 19 remaining packs" }, "linh")
  expect(w.lots.find((l) => l.condition === "AVAILABLE")?.units).toBe(1900)
  expect(w.lots.find((l) => l.condition === "QUARANTINED")?.units).toBe(0)
  expect(accepted(w, order, order.lines[0])).toBe(19)
})
it("preserves historical identities and separates SKU revisions on receipt", () => {
  const { w, run } = context()
  const p = w.products[0]
  run("records.updateProduct", { ...p, pack: "10 tablets", units: 10 }, "hai")
  expect(productAt(w, p.id, 1)?.pack).toBe("100 tablets")
  expect(productAt(w, p.id, 2)?.pack).toBe("10 tablets")
  expect(productAt(w, p.id, 77)).toBeUndefined()
  const data = {
    order: "PO-1039",
    sku: p.id,
    qty: 2,
    lot: "TRIAL",
    expiry: "2099-02-20",
    condition: "AVAILABLE",
  }
  const { id } = run("purchasing.receipt.save", data, "nam")
  run("purchasing.receipt.post", { id }, "nam")
  expect(w.lots[0]).toMatchObject({ lot: "TRIAL", units: 200, skuVersion: 1 })
  for (const path of ["/purchase-orders/PO-1039", "/receipts/" + id, "/invoices/INV-1001"]) {
    const html = render(w, path)
    expect(html).toContain("100 tablets")
    expect(html).not.toContain("10 tablets")
  }
  const line = find(w.orders, "PO-1039").lines[0]
  Object.assign(line, { skuVersion: 2, units: 10 })
  expect(() => run("purchasing.receipt.save", data, "nam")).toThrow("LOT_CONFLICT")
})
it("shows credit action only to finance and displays the net amount after the correction", () => {
  const { w, accept, run, sendBack } = context()
  accept()
  const credit = sendBack(100)
  expect(render(w, "/purchase-orders/PO-1038")).toContain("Link a supplier credit before closing")
  expect(render(w, "/invoices/INV-1001", "mai")).toContain("Link credit")
  expect(render(w, "/invoices/INV-1001", "minh")).not.toContain("Link credit")
  run("purchasing.invoice.credit", credit)
  const html = render(w, "/invoices/INV-1001")
  expect(html).toContain("1895250")
  expect(html).toContain("CR-112")
  expect(render(w, "/purchase-orders/PO-1038")).not.toContain("Link a supplier credit before closing")
})
it("caps each invoice credit and shares a single return across two invoices", () => {
  const { w, order, invoice, accept, run, sendBack } = context()
  run("purchasing.invoice.correct", { ...invoice, qty: 10, reason: "Partial invoice" })
  accept()
  const { id } = run("purchasing.invoice.create", { ...invoice, number: "EX-0002" })
  run("purchasing.invoice.reconcile", { id })
  run("purchasing.invoice.accept", { id })
  const credit = sendBack(1200)
  expect(() => run("purchasing.invoice.credit", credit)).toThrow("CREDIT_INVALID")
  run("purchasing.invoice.credit", { ...credit, units: 1000 })
  expect(canClose(w, order)).toBe(false)
  expect(() => run("purchasing.invoice.credit", { ...credit, id, units: 201, reference: "CR-113" })).toThrow(
    "CREDIT_INVALID",
  )
  run("purchasing.invoice.credit", { ...credit, id, units: 200, reference: "CR-113" })
  expect(canClose(w, order)).toBe(true)
})
