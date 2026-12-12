import { z } from "zod"
import type { Actor, Handler, Invoice, Workspace } from "@/lib/model"
import { check, DomainError, find, nextId, requireRole } from "@/lib/permissions"
import { creditOptions, duplicateInvoice, issueFor, totals } from "./calculations"

const id = z.string().trim().min(1).max(160)
const draft = z.object({
  number: id,
  order: id,
  sku: id,
  qty: z.int().positive(),
  price: z.int().positive(),
  source: id.optional(),
})
const reason = z.string().trim().min(1).max(1000)

function validate(w: Workspace, input: z.infer<typeof draft>, existing?: string) {
  const order = find(w.orders, input.order)
  check(["DISPATCHED", "PARTIALLY_RECEIVED", "RECEIVED"].includes(order.status), "NO_PO_LINK")
  if (input.source) {
    const doc = find(w.documents, input.source)
    check(doc.kind === "SUPPLIER_INVOICE" && doc.supplier === order.supplier, "SUPPLIER_MISMATCH")
  }
  find(w.products, input.sku)
  check(!duplicateInvoice(w, order, input.number, existing), "INVOICE_DUPLICATE")
}

export function createInvoice(w: Workspace, actor: Actor, input: z.input<typeof draft>): Invoice {
  requireRole(actor, "Finance")
  const data = draft.parse(input)
  validate(w, data)
  const invoice: Invoice = {
    ...data,
    total: totals([data]).total,
    created: new Date().toISOString(),
    id: nextId("INV", w.invoices),
    version: 1,
    status: "DRAFT",
  }
  w.invoices.unshift(invoice)
  return invoice
}

export const invoices: Handler = (w, actor, action, payload) => {
  requireRole(actor, "Finance")
  if (action === "purchasing.invoice.create") {
    const { id } = createInvoice(w, actor, draft.omit({ source: true }).parse(payload))
    return { id, href: "/invoices/" + id }
  }
  const { id: target } = z.object({ id }).parse(payload)
  const invoice = find(w.invoices, target)
  if (action === "purchasing.invoice.credit") {
    const {
      stock,
      units,
      reference,
      reason: note,
    } = z.strictObject({ id, stock: id, units: z.int().positive(), reference: id, reason }).parse(payload)
    const option = creditOptions(w, invoice).find((c) => c.stock === stock)
    check(option && units <= option.limit, "CREDIT_INVALID")
    check(!duplicateInvoice(w, find(w.orders, invoice.order), reference), "INVOICE_DUPLICATE")
    const correction = {
      stock,
      units,
      reference,
      reason: note,
      time: new Date().toISOString(),
      actor: actor.id,
    }
    invoice.credits = [...(invoice.credits ?? []), correction]
    if (invoice.status !== "ACCEPTED") {
      invoice.status = "DRAFT"
      invoice.issue = undefined
    }
    invoice.version++
    return { id: invoice.id }
  }
  check(!["ACCEPTED", "REJECTED"].includes(invoice.status), "BAD_STATE")
  if (action === "purchasing.invoice.correct") {
    check(!invoice.credits?.length, "CREDIT_INVALID")
    const data = draft.omit({ source: true }).extend({ reason }).parse(payload)
    validate(w, { ...data, source: invoice.source }, invoice.id)
    Object.assign(invoice, data, { status: "DRAFT", total: totals([data]).total, issue: undefined })
  } else if (action === "purchasing.invoice.reconcile") {
    invoice.issue = issueFor(w, invoice)
    invoice.status = invoice.issue ? "EXCEPTION" : "MATCHED"
  } else if (action === "purchasing.invoice.accept") {
    check(invoice.status === "MATCHED", "BAD_STATE")
    const issue = issueFor(w, invoice)
    if (issue) throw new DomainError(issue)
    invoice.status = "ACCEPTED"
  } else if (action === "purchasing.invoice.reject") {
    invoice.reason = z.object({ reason }).parse(payload).reason
    invoice.status = "REJECTED"
  } else throw new DomainError("NOT_FOUND", 404)
  invoice.version++
  return { id: invoice.id }
}
