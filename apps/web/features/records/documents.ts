import { z } from "zod"
import type { Workspace, Actor, SourceDoc, Handler } from "../../lib/model"
import { check, find, nextId, requireRole } from "../../lib/permissions"
import { createInvoice } from "../purchasing/invoicing"
import { today } from "../purchasing/calculations"
import {
  activeDoc,
  criticalRow,
  mayReview,
  sourceAmounts,
  excludedReasons,
  kinds,
  resolved,
  unresolved,
  validValues,
} from "./format"
import { extract, readFile, upload } from "./files"
import { blocked, gates } from "./matching"
const field = z.string().trim().min(1).max(250)
const target = z.object({ id: field })
const reviewInput = target
  .extend({
    row: field,
    version: z.int().positive(),
    decision: z.enum(["claim", "release", "exclude", "escalate", "correct", "confirm", "reopen"]),
    reason: field.optional(),
    sku: field.optional(),
    quantity: field.optional(),
    price: field.optional(),
  })
  .strict()
function ready(doc: SourceDoc) {
  doc.status = doc.confirmed && !doc.rows.some(unresolved) ? "READY" : "NEEDS_REVIEW"
}
function ingest(w: Workspace, actor: Actor, payload: unknown) {
  requireRole(actor, "Reviewer", "Buyer", "Warehouse", "Finance")
  const input = upload.extend({ supplier: z.string(), kind: z.enum(kinds) }).parse(payload)
  if (input.kind !== "PURCHASE_LIST" || input.supplier) check(find(w.suppliers, input.supplier).active, "INACTIVE")
  const { hash, rows } = readFile(input, false)
  const existing = w.documents.find((d) => d.hash === hash)
  if (existing) return { id: existing.id, href: "/documents/" + existing.id, message: "DUPLICATE_DOCUMENT" }
  const id = nextId("DOC", w.documents)
  const doc: SourceDoc = {
    id,
    name: input.name,
    hash,
    kind: input.kind,
    supplier: input.supplier,
    version: 1,
    run: 1,
    rows: extract(w, rows, input),
    status: "NEEDS_REVIEW",
    confirmed: true,
    created: new Date().toISOString(),
  }
  ready(doc)
  w.documents.unshift(doc)
  return { id, href: "/documents/" + id }
}
function review(w: Workspace, actor: Actor, payload: unknown) {
  requireRole(actor, "Reviewer", "Buyer", "Catalog")
  const input = reviewInput.parse(payload)
  const doc = find(w.documents, input.id)
  const row = find(doc.rows, input.row)
  check(mayReview(actor, row, input.decision), "FORBIDDEN", 403)
  const critical = criticalRow(row)
  check(activeDoc(doc), "LOCKED_DOCUMENT")
  check(row.version === input.version, "STALE_VERSION", 409)
  const owned = row.assigned === actor.id && Number(row.lease) > Date.now()
  const { decision, reason } = input
  const before = row.status
  if (decision === "reopen") {
    check(!unresolved(row) && reason, "REVIEW_REASON")
    row.status = "NEEDS_REVIEW"
    row.reason = "REOPENED"
    delete row.sku
    delete row.skuVersion
  } else {
    check(unresolved(row), "LOCKED_DOCUMENT")
    if (decision === "claim") {
      check(!row.assigned || owned || Number(row.lease) <= Date.now(), "CLAIM_REQUIRED", 409)
      row.assigned = actor.id
    } else {
      check(owned, "CLAIM_REQUIRED", 409)
      if (decision === "exclude") {
        row.reason = z.enum(excludedReasons).parse(reason)
        row.status = "EXCLUDED"
      } else if (decision === "escalate") {
        check(reason && !row.escalated, "REVIEW_REASON")
        row.escalated = true
      } else if (decision === "correct") {
        check(reason && !row.corrected, "EVIDENCE_REQUIRED")
        const evidence = row.evidence
        if (evidence) {
          check(
            evidence.source && evidence.sku === input.sku && !input.price && !input.quantity,
            "EVIDENCE_REQUIRED",
          )
          const p = find(w.products, evidence.sku)
          const updated = { ...row, observed: { ...row.observed, ...evidence }, corrected: true }
          check(!blocked(gates(updated, p, doc.supplier)), "IDENTITY_GATE_FAILED")
          row.observed = updated.observed
          row.critical = true
        } else {
          const amounts = sourceAmounts(row, doc.kind)
          check(
            amounts &&
              input.quantity === String(amounts.quantity) &&
              (amounts.price === null ? !input.price : input.price === String(amounts.price)) &&
              !input.sku,
            "EVIDENCE_REQUIRED",
          )
          Object.assign(row, amounts)
        }
        row.corrected = true
        if (evidence || before !== "REJECTED_CONFLICT") {
          row.status = "NEEDS_REVIEW"
          row.reason = "AWAITING_CONFIRMATION"
        }
      } else if (decision === "confirm") {
        const p = find(w.products, field.parse(input.sku))
        check(row.status !== "REJECTED_CONFLICT" && !blocked(gates(row, p, doc.supplier)), "IDENTITY_GATE_FAILED")
        check(validValues(row, doc.kind), "MISSING_VALUES")
        row.sku = p.id
        row.skuVersion = p.version
        row.status = "MANUAL_MATCHED"
        row.reason = "MANUAL_MATCHED"
      }
    }
  }
  if (decision === "claim" || decision === "correct") row.lease = Date.now() + 15 * 60000
  else {
    delete row.assigned
    delete row.lease
  }
  if (critical || row.escalated) row.critical = true
  if (!unresolved(row)) delete row.escalated
  row.notes.unshift(
    [
      new Date().toISOString(),
      actor.name,
      "v" + row.version,
      before,
      decision,
      reason,
      input.sku,
      input.quantity,
      input.price,
    ]
      .filter(Boolean)
      .join(" · "),
  )
  row.version++
  doc.version++
  ready(doc)
  return { id: doc.id }
}
function apply(w: Workspace, actor: Actor, payload: unknown) {
  requireRole(actor, "Buyer", "Reviewer", "Warehouse", "Finance")
  const doc = find(w.documents, target.parse(payload).id)
  const rows = doc.rows.filter(resolved)
  check(doc.status === "READY" && doc.confirmed && rows.length && !doc.rows.some(unresolved), "LOCKED_DOCUMENT")
  if (doc.kind !== "PURCHASE_LIST") check(find(w.suppliers, doc.supplier).active, "INACTIVE")
  const lines = rows.map((r) => {
    const p = find(w.products, field.parse(r.sku))
    check(
      p.version === r.skuVersion && !blocked(gates(r, p, doc.supplier)) && validValues(r, doc.kind),
      "STALE_PRODUCT",
    )
    return { sku: p.id, skuVersion: p.version, qty: r.quantity!, price: r.price! }
  })
  check(new Set(lines.map((l) => l.sku)).size === lines.length, "DUPLICATE_LINE")
  const created = new Date().toISOString()
  let href: string
  switch (doc.kind) {
    case "SUPPLIER_QUOTE": {
      requireRole(actor, "Buyer", "Admin")
      const { moq, days, until } = target
        .extend({ moq: z.int().positive().max(100000), days: z.int().nonnegative().max(365), until: z.iso.date() })
        .strict()
        .parse(payload)
      check(until >= today(), "EXPIRED_OFFER")
      check(
        lines.every((l) => l.qty >= moq),
        "INVALID_MOQ",
      )
      let next = Number(nextId("OFF", w.offers).slice(4))
      const offers = lines.map(({ sku, skuVersion, qty, price }) => ({
        id: "OFF-" + next++,
        supplier: doc.supplier,
        sku,
        skuVersion,
        price,
        available: qty,
        days,
        moq,
        until,
        source: doc.id,
        version: 1,
      }))
      w.offers.unshift(...offers)
      href = "/offers?source=" + doc.id
      break
    }
    case "PURCHASE_LIST": {
      requireRole(actor, "Buyer")
      const { warehouse } = target.extend({ warehouse: field }).strict().parse(payload)
      check(find(w.warehouses, warehouse).active, "INACTIVE")
      const id = nextId("PR", w.requests)
      w.requests.unshift({
        id,
        title: doc.name,
        warehouse,
        created,
        lines: lines.map(({ sku, qty }) => ({ sku, qty })),
        version: 1,
        status: "DRAFT",
      })
      href = "/purchase-requests/" + id
      break
    }
    case "SUPPLIER_INVOICE": {
      requireRole(actor, "Finance")
      check(lines.length === 1, "MULTI_INVOICE")
      const { number, order } = target.extend({ number: field, order: field }).strict().parse(payload)
      const { sku, qty, price } = lines[0]
      check(
        find(w.orders, order).lines.some((l) => l.sku === sku && l.skuVersion === lines[0].skuVersion),
        "IDENTITY_GATE_FAILED",
      )
      const invoice = createInvoice(w, actor, { source: doc.id, number, order, sku, qty, price })
      href = "/invoices/" + invoice.id
    }
  }
  doc.status = "APPLIED"
  doc.target = href
  doc.version++
  return { href, id: doc.id }
}
export const documents: Handler = (w, actor, action, payload) => {
  if (action === "records.upload") return ingest(w, actor, payload)
  if (action === "records.review") return review(w, actor, payload)
  if (action === "records.apply") return apply(w, actor, payload)
  requireRole(actor, "Admin", "Operator")
  const doc = find(w.documents, target.parse(payload).id)
  check(doc.status === "FAILED" || doc.status === "QUEUED", "LOCKED_DOCUMENT")
  if (action === "records.cancel") doc.status = "CANCELLED"
  else {
    check(action === "records.retry" && doc.rows.length, "LOCKED_DOCUMENT")
    delete doc.issue
    doc.run++
    ready(doc)
  }
  doc.version++
  return { id: doc.id }
}
