import { z } from "zod"
import type { Actor, Demand, Handler, Order, Workspace } from "@/lib/model"
import { check, DomainError, find, nextId, requireRole } from "@/lib/permissions"
import {
  canClose,
  demandLeft,
  eligible,
  isParticipant,
  packUnits,
  remaining,
  today,
  totals,
  validOrder,
} from "./calculations"

const id = z.string().trim().min(1).max(160)
const qty = z.int().positive().max(1000000)
const detail = z.object({ id, reason: z.string().trim().min(1).max(1000).optional() })
const base = z.object({ id: id.optional(), title: id, warehouse: id })
const allocation = z
  .array(z.object({ offer: id, qty, offerVersion: z.int().optional() }))
  .min(1)
  .max(150)
const request = base.extend({
  needBy: z.iso.date().optional(),
  lines: z
    .array(z.object({ sku: id, qty }))
    .min(1)
    .max(100),
})
const draft = base.extend({
  lines: allocation,
  note: z.string().trim().max(1000).optional(),
  priority: z.boolean().optional(),
})

export function buildOrder(w: Workspace, actor: Actor, input: z.input<typeof draft>): Order {
  requireRole(actor, "Buyer")
  const { warehouse, title, lines, note, priority } = draft.parse(input)
  check(find(w.warehouses, warehouse).active, "INACTIVE")
  const supplier = find(w.offers, lines[0].offer).supplier
  const entries = lines.map(({ offer, qty, offerVersion }) => {
    const o = find(w.offers, offer)
    const p = find(w.products, o.sku)
    check(o.supplier === supplier && eligible(w, o, qty), "OFFER_INVALID")
    check(offerVersion === undefined || o.version === offerVersion, "STALE_TERMS")
    return {
      qty,
      offer,
      price: o.price,
      sku: p.id,
      units: p.units,
      skuVersion: p.version,
      offerVersion: o.version,
    }
  })
  check(new Set(entries.map((l) => l.sku)).size === entries.length, "DUPLICATE_SKU")
  return {
    id: nextId("PO", w.orders),
    title,
    warehouse,
    author: actor.id,
    lines: entries,
    ...totals(entries),
    supplier,
    status: "DRAFT",
    version: 1,
    created: new Date().toISOString(),
    note: note ?? "",
    priority: priority ?? false,
  }
}

function source(w: Workspace, actor: Actor, r: Demand, lines: z.infer<typeof allocation>) {
  check(r.status === "OPEN", "BAD_STATE")
  const groups = new Map<string, typeof lines>()
  const balance = demandLeft(w, r)
  for (const line of lines) {
    const offer = find(w.offers, line.offer)
    const demand = balance.find((l) => l.sku === offer.sku)
    check(demand && demand.qty >= line.qty, "ALLOCATION")
    demand.qty -= line.qty
    const group = groups.get(offer.supplier) ?? []
    group.push(line)
    groups.set(offer.supplier, group)
  }
  const drafts = Array.from(groups.values(), (entries) =>
    buildOrder(w, actor, { title: r.title, warehouse: r.warehouse, lines: entries }),
  )
  for (const order of drafts) {
    order.id = nextId("PO", w.orders)
    order.request = r.id
    w.orders.unshift(order)
  }
  r.order = drafts[0].id
  r.status = balance.every((l) => l.qty === 0) ? "SOURCED" : "OPEN"
}

export const requests: Handler = (w, actor, action, payload) => {
  requireRole(actor, "Buyer")
  if (action === "purchasing.request.save") {
    const data = request.parse(payload)
    check(
      find(w.warehouses, data.warehouse).active && data.lines.every((l) => find(w.products, l.sku).active),
      "INACTIVE",
    )
    check(new Set(data.lines.map((l) => l.sku)).size === data.lines.length, "DUPLICATE_SKU")
    check(!data.needBy || data.needBy >= today(), "NEED_DATE")
    const old = data.id ? find(w.requests, data.id) : undefined
    check(!old || old.status === "DRAFT", "BAD_STATE")
    const r: Demand = {
      ...data,
      id: old?.id ?? nextId("PR", w.requests),
      needBy: data.needBy,
      status: "DRAFT",
      version: (old?.version ?? 0) + 1,
      created: old?.created ?? new Date().toISOString(),
    }
    if (old) Object.assign(old, r)
    else w.requests.unshift(r)
    return { id: r.id, href: "/purchase-requests/" + r.id }
  }
  const { id: target, reason } = detail.parse(payload)
  const r = find(w.requests, target)
  if (action === "purchasing.request.open") {
    check(r.status === "DRAFT", "BAD_STATE")
    check(
      find(w.warehouses, r.warehouse).active && r.lines.every((l) => find(w.products, l.sku).active),
      "INACTIVE",
    )
    r.status = "OPEN"
  } else if (action === "purchasing.request.cancel") {
    check(
      reason &&
        ["DRAFT", "OPEN"].includes(r.status) &&
        !w.orders.some((o) => o.request === r.id && o.status !== "CANCELLED"),
      "BAD_STATE",
    )
    r.status = "CANCELLED"
  } else if (action === "purchasing.request.source") {
    source(w, actor, r, z.object({ lines: allocation }).parse(payload).lines)
  } else throw new DomainError("NOT_FOUND", 404)
  r.version++
  return { id: r.id }
}

function archive(o: Order, actor: Actor, reason?: string) {
  if (o.history?.at(-1)?.version === o.version) return
  o.history = [
    ...(o.history ?? []),
    {
      status: o.status,
      version: o.version,
      lines: o.lines,
      total: o.total,
      at: new Date().toISOString(),
      actor: o.status === "DRAFT" ? o.author : actor.id,
      reason,
    },
  ]
}

function saveOrder(w: Workspace, actor: Actor, payload: unknown, preview: boolean) {
  const data = draft.parse(payload)
  const o = buildOrder(w, actor, data)
  const previous = data.id ? find(w.orders, data.id) : undefined
  if (previous) {
    check(previous.status === "DRAFT", "BAD_STATE")
    if (previous.request) {
      check(
        o.warehouse === previous.warehouse &&
          o.lines.length === previous.lines.length &&
          o.lines.every((l) => previous.lines.some((p) => p.sku === l.sku && p.qty === l.qty)),
        "ALLOCATION",
      )
    }
    Object.assign(o, {
      id: previous.id,
      request: previous.request,
      created: previous.created,
      version: previous.version + 1,
    })
  }
  if (preview) return { preview: o }
  if (previous) {
    archive(previous, actor)
    Object.assign(previous, o)
  } else w.orders.unshift(o)
  return { id: o.id, href: "/purchase-orders/" + o.id }
}

export const orders: Handler = (w, actor, action, payload) => {
  const op = action.slice("purchasing.order.".length)
  if (op === "dispatch" || op === "cancel") requireRole(actor, "Buyer", "Approver")
  else if (op === "approveResidual") requireRole(actor, "Approver")
  else requireRole(actor, "Buyer")
  if (op === "save" || op === "preview") return saveOrder(w, actor, payload, op === "preview")
  const { id, reason } = detail.parse(payload)
  const o = find(w.orders, id)
  const time = new Date().toISOString()
  switch (op) {
    case "submit":
      check(o.status === "DRAFT", "BAD_STATE")
      check(validOrder(w, o), "STALE_TERMS")
      archive(o, actor)
      o.lines = o.lines.map((l) => ({ ...l, units: packUnits(w, l) }))
      o.status = "SUBMITTED"
      o.submitted = time
      o.author = actor.id
      break
    case "revise":
      check(["SUBMITTED", "APPROVED", "REJECTED"].includes(o.status) && reason, "BAD_STATE")
      archive(o, actor, reason)
      Object.assign(o, {
        status: "DRAFT",
        submitted: undefined,
        steps: undefined,
        reason: undefined,
        decidedBy: undefined,
        decidedAt: undefined,
      })
      break
    case "dispatch":
      check(o.status === "APPROVED" && !o.steps?.some((s) => !s.by), "BAD_STATE")
      check(validOrder(w, o), "STALE_TERMS")
      archive(o, actor)
      o.status = "DISPATCHED"
      o.dispatchRef = "SIM-" + o.id + "-" + o.version
      o.lines = o.lines.map((l) => ({ ...l, units: packUnits(w, l) }))
      break
    case "cancel": {
      check(reason && ["DRAFT", "SUBMITTED", "APPROVED", "DISPATCHED"].includes(o.status), "BAD_STATE")
      check(
        !w.receipts.some((r) => r.order === id && r.status !== "CANCELLED") &&
          !w.invoices.some((i) => i.order === id && i.status !== "REJECTED"),
        "OPEN_ITEMS",
      )
      archive(o, actor, reason)
      o.status = "CANCELLED"
      o.reason = reason
      if (o.request) {
        const r = find(w.requests, o.request)
        r.status = "OPEN"
        r.order = w.orders.find((order) => order.request === r.id && order.status !== "CANCELLED")?.id
        r.version++
      }
      break
    }
    case "residual":
    case "approveResidual": {
      check(o.status === "PARTIALLY_RECEIVED" && o.dispatchRef, "BAD_STATE")
      check(!w.receipts.some((r) => r.order === o.id && r.status === "DRAFT"), "OPEN_ITEMS")
      const lines = o.lines.map((l) => ({ sku: l.sku, qty: remaining(w, o, l) })).filter((l) => l.qty > 0)
      if (op === "residual") {
        check(reason && !o.residual, "BAD_STATE")
        o.residual = { requestedBy: actor.id, reason, lines }
      } else {
        check(
          o.residual && o.residual.requestedBy !== actor.id && !isParticipant(o, actor.id),
          "FORBIDDEN",
          403,
        )
        check(JSON.stringify(o.residual.lines) === JSON.stringify(lines), "STALE_TERMS")
        archive(o, actor, o.residual.reason)
        o.residual = { ...o.residual, by: actor.id, at: time }
        o.status = "RECEIVED"
      }
      break
    }
    case "close":
      check(canClose(w, o), "OPEN_ITEMS")
      archive(o, actor)
      o.status = "CLOSED"
      break
    default:
      throw new DomainError("NOT_FOUND", 404)
  }
  o.version++
  return { id }
}
