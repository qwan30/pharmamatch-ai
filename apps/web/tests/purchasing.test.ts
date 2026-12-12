import { describe, expect, it } from "vitest"
import type { Actor, Role, Workspace } from "../lib/model"
import { handle } from "../features/purchasing/server"
import { isParticipant, totals } from "../features/purchasing/calculations"
import { seed } from "../server/seed"
import { perform } from "../server/operations"

const sku = "TEST-01"
const warehouse = "WH-1"
const title = "Refill"
const offer = "OFF-1"
const lines = [{ offer, qty: 20 }]
const draft = { title, warehouse, lines }

function setup() {
  const w: Workspace = {
    id: "TENANT",
    name: "Demo",
    version: 1,
    policy: "independent",
    members: [],
    warehouses: [{ id: warehouse, name: "Main", active: true, location: "SG", code: "MAIN", version: 1 }],
    products: [
      {
        id: sku,
        name: "Product A",
        code: sku,
        strength: "X",
        category: "demo",
        manufacturer: "A",
        active: true,
        ingredient: "A",
        form: "A",
        pack: "100",
        units: 100,
        version: 1,
        history: [],
      },
    ],
    suppliers: [1, 2].map((n) => ({
      id: "S-" + n,
      name: "Supplier " + n,
      active: true,
      email: "",
      city: "",
      version: 1,
    })),
    offers: [1, 2].map((n) => ({
      id: "OFF-" + n,
      sku,
      supplier: "S-" + n,
      moq: 5,
      available: 50,
      price: 95000,
      days: 1,
      until: "2099-01-01",
      version: 1,
    })),
    orders: [],
    requests: [],
    receipts: [],
    lots: [],
    movements: [],
    invoices: [],
    stock: [],
    imports: [],
    threads: [],
    audit: [],
    documents: [],
  }
  const run = (op: string, payload: unknown, role: Role = "Buyer") => {
    const actor: Actor = { id: role, name: role, roles: [role] }
    return handle(w, actor, "purchasing." + op, payload)
  }
  function approve() {
    const { id } = run("order.save", draft)
    run("order.submit", { id })
    Object.assign(w.orders[0], {
      status: "APPROVED",
      decidedBy: "Approver",
      steps: [{ title: "Reviewer", by: "Approver" }],
    })
    return w.orders[0]
  }
  function dispatch() {
    const order = approve()
    run("order.dispatch", { id: order.id })
    return order
  }
  function receipt(qty: number, condition = "AVAILABLE", expiry = "2099-01-01") {
    return run(
      "receipt.save",
      { order: w.orders[0].id, sku, qty, lot: "SYN-L1", condition, expiry },
      "Warehouse",
    )
  }
  function receive(qty: number, condition = "AVAILABLE") {
    const { id } = receipt(qty, condition)
    run("receipt.post", { id }, "Warehouse")
    return id
  }
  function bill(number: string, qty: number, price = 95000) {
    const { id } = run("invoice.create", { number, qty, price, sku, order: w.orders[0].id }, "Finance")
    run("invoice.reconcile", { id }, "Finance")
    return { id }
  }
  return { w, run, approve, dispatch, receipt, receive, bill }
}

describe("Procurement", () => {
  it("keeps the creator, editor and submitter ineligible to approve after handoff", () => {
    const { w, run } = setup()
    const { id } = run("order.save", draft)
    handle(w, { id: "editor", name: "B", roles: ["Buyer"] }, "purchasing.order.save", {
      ...draft,
      id,
      title: "Revised",
    })
    handle(w, { id: "submitter", name: "C", roles: ["Buyer"] }, "purchasing.order.submit", { id })
    expect(
      ["Buyer", "editor", "submitter", "reviewer"].map((person) => isParticipant(w.orders[0], person)),
    ).toEqual([true, true, true, false])
  })
  it("uses integer VND half-up and rejects overflow", () => {
    expect(totals([{ qty: 20, price: 95000 }])).toEqual({ subtotal: 1900000, tax: 95000, total: 1995000 })
    expect(totals([{ qty: 1, price: 10 }]).tax).toBe(1)
    expect(() => totals([{ qty: 2, price: Number.MAX_SAFE_INTEGER }])).toThrow()
  })
  it("validates permissions, active versions and MOQ at the server", () => {
    const { w, run } = setup()
    expect(() => run("order.save", draft, "Admin")).toThrow("FORBIDDEN")
    expect(() => run("order.save", { ...draft, lines: [{ offer, qty: 4 }] })).toThrow("OFFER_INVALID")
    w.offers[0].skuVersion = 2
    expect(() => run("order.save", draft)).toThrow("OFFER_INVALID")
    expect(w.orders).toHaveLength(0)
  })
  it("splits exact demand across suppliers once, and frees cancelled allocations", () => {
    const { w, run } = setup()
    const { id } = run("request.save", { title, warehouse, lines: [{ sku, qty: 20 }] })
    run("request.open", { id })
    const plan = {
      id,
      lines: [
        { offer, qty: 8 },
        { offer: "OFF-2", qty: 12 },
      ],
    }
    expect(() => run("request.source", { id, lines: [{ offer, qty: 21 }] })).toThrow("ALLOCATION")
    run("request.source", plan)
    expect(w.orders).toHaveLength(2)
    expect(w.requests[0].status).toBe("SOURCED")
    expect(() => run("request.source", plan)).toThrow()
    run("order.cancel", { id: w.orders[0].id, reason: "wrong terms" })
    expect(w.requests[0].status).toBe("OPEN")
  })
  it("rejects stale dispatch then resets approvals on revision", () => {
    const { approve, run, w } = setup()
    const order = approve()
    w.offers[0].version++
    expect(() => run("order.dispatch", { id: order.id })).toThrow("STALE_TERMS")
    run("order.revise", { id: order.id, reason: "Updated offer" })
    expect(order.steps).toBeUndefined()
    expect(order.status).toBe("DRAFT")
    expect(order.history?.at(-1)?.lines[0].price).toBe(95000)
  })
})

describe("Inbound and reconciliation", () => {
  it("will not accept an invoice when its reviewed source identifies a different pack revision", () => {
    const { w, dispatch, receive, bill, run } = setup()
    dispatch()
    receive(20)
    const target = bill("IN-44", 20)
    w.invoices[0].source = "DOC-1"
    w.documents.push({
      id: "DOC-1",
      name: "Invoice",
      supplier: "S-1",
      kind: "SUPPLIER_INVOICE",
      created: "2026-01-01",
      status: "APPLIED",
      version: 1,
      run: 1,
      hash: "",
      confirmed: true,
      rows: [
        {
          id: "1",
          raw: sku,
          sku,
          skuVersion: 2,
          quantity: 20,
          price: 95000,
          status: "MANUAL_MATCHED",
          reason: "",
          source: "",
          original: "",
          version: 1,
          notes: [],
        },
      ],
    })
    expect(() => run("invoice.accept", target, "Finance")).toThrow("PACK_MISMATCH")
    expect(w.invoices[0].status).toBe("MATCHED")
  })
  it("rejects arrival at dock without changing physical stock or order fulfillment", () => {
    const { w, run, dispatch } = setup()
    const o = dispatch()
    const { id } = run(
      "receipt.save",
      {
        order: o.id,
        sku,
        lot: "BAD",
        qty: 2,
        condition: "QUARANTINED",
        rejected: true,
        note: "Damaged seal",
        expiry: "2039-01-01",
      },
      "Warehouse",
    )
    run("receipt.post", { id }, "Warehouse")
    expect(o.status).toBe("DISPATCHED")
    expect(w.movements).toHaveLength(0)
    expect(w.lots).toHaveLength(0)
  })
  it("requires independent quarantine inspection and posts two balanced transfer entries", () => {
    const { w, dispatch, receive, run } = setup()
    dispatch()
    const id = receive(20, "QUARANTINED")
    const payload = { id, reason: "Inspection complete" }
    expect(() => run("receipt.release", payload, "Warehouse")).toThrow("FORBIDDEN")
    handle(w, { id: "B", name: "B", roles: ["Warehouse"] }, "purchasing.receipt.release", payload)
    expect(w.movements.map((m) => m.delta)).toEqual([2000, -2000, 2000])
    expect(w.lots.find((l) => l.condition === "QUARANTINED")?.units).toBe(0)
    expect(w.lots.find((l) => l.condition === "AVAILABLE")?.units).toBe(2000)
  })
  it("prevents posting to a lot with a pending adjustment, keeping it approvable", () => {
    const { w, dispatch, receive, run } = setup()
    dispatch()
    receive(12)
    run(
      "stock.request",
      { lotId: w.lots[0].id, kind: "adjustments", delta: -5, reason: "count" },
      "Warehouse",
    )
    expect(() => receive(8)).toThrow("OPEN_ITEMS")
    expect(w.lots[0].units).toBe(1200)
  })
  it("requires independent review to cancel remaining packs before closure", () => {
    const { w, run, dispatch, receive, bill } = setup()
    const { id } = dispatch()
    receive(12)
    run("order.residual", { id, reason: "Discontinued" })
    expect(() =>
      handle(w, { id: "Buyer", name: "Buyer", roles: ["Approver"] }, "purchasing.order.approveResidual", {
        id,
      }),
    ).toThrow("FORBIDDEN")
    run("order.approveResidual", { id }, "Approver")
    run("invoice.accept", bill("INV-4", 12), "Finance")
    run("order.close", { id })
    expect(w.orders[0].status).toBe("CLOSED")
  })
  it("posts 12 then 8 packs with exact snapshot units and blocks competing drafts", () => {
    const { w, dispatch, receive, receipt, run } = setup()
    const order = dispatch()
    expect(order.dispatchRef).toMatch(/^SIM-PO-/)
    w.products[0].units = 200
    w.products[0].version++
    const obsolete = receipt(9)
    const id = receive(12)
    expect(order.status).toBe("PARTIALLY_RECEIVED")
    expect(w.lots[0].units).toBe(1200)
    expect(() => run("receipt.post", { id }, "Warehouse")).toThrow()
    expect(() => run("receipt.post", obsolete, "Warehouse")).toThrow("OVER_RECEIPT")
    receive(8)
    expect(order.status).toBe("RECEIVED")
    expect(w.lots[0].units).toBe(2000)
    expect(w.movements.map((m) => m.delta).sort()).toEqual([1200, 800])
  })
  it("excludes expired and quarantined goods and blocks negative stock", () => {
    const { w, dispatch, receipt, receive, run, bill } = setup()
    dispatch()
    expect(() => receipt(20, "AVAILABLE", "2020-01-01")).toThrow("EXPIRED")
    receive(20, "QUARANTINED")
    const invoice = bill("INV-1", 20)
    expect(w.invoices[0].issue).toBe("QUARANTINE_PENDING")
    expect(() => run("invoice.accept", invoice, "Finance")).toThrow()
    expect(() =>
      run(
        "stock.request",
        { lotId: w.lots[0].id, kind: "adjustments", delta: -2001, reason: "count" },
        "Warehouse",
      ),
    ).toThrow("BALANCE")
    expect(w.stock).toHaveLength(0)
  })
  it("blocks price variance, duplicate number and revalidates simultaneous bills on acceptance", () => {
    const { w, dispatch, receive, run, bill } = setup()
    const order = dispatch()
    receive(20)
    const wrong = bill("IN-1", 20, 95001)
    expect(w.invoices[0].issue).toBe("UNIT_PRICE_VARIANCE")
    expect(() => run("invoice.accept", wrong, "Finance")).toThrow()
    run("invoice.reject", { ...wrong, reason: "Incorrect price" }, "Finance")
    const first = bill("IN-2", 20)
    expect(() => bill(" in-2 ", 20)).toThrow("INVOICE_DUPLICATE")
    const duplicate = bill("IN-3", 20)
    expect(() => run("order.close", { id: order.id })).toThrow("OPEN_ITEMS")
    expect(() => run("invoice.accept", first)).toThrow("FORBIDDEN")
    run("invoice.accept", first, "Finance")
    expect(() => run("invoice.accept", duplicate, "Finance")).toThrow("ALREADY_BILLED")
    run("invoice.reject", { ...duplicate, reason: "Already billed" }, "Finance")
    run("order.close", { id: order.id })
    expect(order.status).toBe("CLOSED")
  })
})

describe("Shared demo workspace", () => {
  it("previews and completes one independent PO, receipt, reconciliation and closure", () => {
    const w = seed("north")
    const apply = (actor: string, action: string, payload: unknown) =>
      perform(
        w,
        w.members.find((m) => m.id === actor)!,
        { action, payload },
      )
    const input = { title, warehouse: w.warehouses[0].id, lines: [{ offer: w.offers[0].id, qty: 20 }] }
    const version = w.version
    expect(apply("minh", "purchasing.order.preview", input).preview?.total).toBe(1995000)
    expect(w.version).toBe(version)
    const { id } = apply("minh", "purchasing.order.save", input)
    const order = w.orders[0]
    apply("minh", "purchasing.order.submit", { id })
    apply("lan", "approval.decide", { id, decision: "approve" })
    apply("minh", "purchasing.order.dispatch", { id })
    const sku = order.lines[0].sku
    for (const qty of [12, 8]) {
      const receipt = apply("nam", "purchasing.receipt.save", {
        order: id,
        sku,
        lot: "L-" + qty,
        expiry: "2099-01-01",
        condition: "AVAILABLE",
        qty,
      })
      apply("nam", "purchasing.receipt.post", { id: receipt.id })
    }
    const invoice = apply("mai", "purchasing.invoice.create", {
      number: "NEW-123",
      order: id,
      sku,
      qty: 20,
      price: 95000,
    })
    apply("mai", "purchasing.invoice.reconcile", { id: invoice.id })
    apply("mai", "purchasing.invoice.accept", { id: invoice.id })
    apply("minh", "purchasing.order.close", { id })
    expect(order.status).toBe("CLOSED")
    expect(new Set(order.history?.map((h) => h.version)).size).toBe(order.history?.length)
    expect(w.audit[0].target).toBe(id)
  })
  it("rechecks independent return approval and movement balance", () => {
    const w = seed("north")
    const apply = (actor: string, action: string, payload: unknown) =>
      perform(
        w,
        w.members.find((m) => m.id === actor)!,
        { action, payload },
      )
    const lot = w.lots[0]
    const { id } = apply("linh", "purchasing.stock.request", {
      lotId: lot.id,
      kind: "returns",
      delta: -100,
      receipt: w.receipts[0].id,
      reason: "Damaged",
    })
    expect(() => apply("linh", "approval.decide", { id, decision: "approve" })).toThrow("SELF_APPROVAL")
    apply("lan", "approval.decide", { id, decision: "approve" })
    expect(lot.units).toBe(1900)
    expect(w.movements.filter((m) => m.lotId === lot.id).reduce((n, m) => n + m.delta, 0)).toBe(lot.units)
  })
})
