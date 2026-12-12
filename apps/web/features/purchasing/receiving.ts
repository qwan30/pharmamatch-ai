import { z } from "zod"
import type { Actor, Handler, Lot, Order, Receipt, Workspace } from "@/lib/model"
import { check, DomainError, find, nextId, requireRole } from "@/lib/permissions"
import { lotMatches, packUnits, pendingStock, remaining, returns, returned, today } from "./calculations"

const id = z.string().trim().min(1).max(160)
const reason = z.string().trim().min(1).max(1000)
const receipt = z.object({
  id: id.optional(),
  order: id,
  sku: id,
  lot: id,
  expiry: z.iso.date(),
  qty: z.int().positive().max(1000000),
  condition: z.enum(["AVAILABLE", "QUARANTINED"]),
  rejected: z.boolean().optional(),
  note: z.string().trim().max(1000).optional(),
})
const stock = z.object({
  lotId: id,
  receipt: id.optional(),
  kind: z.enum(["adjustments", "returns"]),
  delta: z
    .int()
    .min(-1000000000)
    .max(1000000000)
    .refine((n) => n !== 0),
  reason,
})

function validate(w: Workspace, o: Order, r: Receipt) {
  check(o.dispatchRef && ["DISPATCHED", "PARTIALLY_RECEIVED"].includes(o.status), "BAD_STATE")
  const line = o.lines.find((l) => l.sku === r.sku)
  check(o.warehouse === r.warehouse && line && line.skuVersion === r.skuVersion, "SKU_MISMATCH")
  check(find(w.warehouses, o.warehouse).active, "INACTIVE")
  const units = packUnits(w, line)
  check(units && Number.isSafeInteger(r.qty * units), "PACK_MISMATCH")
  check(r.qty <= remaining(w, o, line), "OVER_RECEIPT")
  if (r.rejected) check(r.note, "INSPECTION")
  else {
    check(r.condition === "QUARANTINED" || r.expiry > today(), "EXPIRED")
    check(
      !w.lots.some(
        (l) =>
          l.lot === r.lot &&
          l.warehouse === r.warehouse &&
          l.sku === r.sku &&
          (l.expiry !== r.expiry || l.skuVersion !== r.skuVersion),
      ),
      "LOT_CONFLICT",
    )
  }
  return r.qty * units
}

function move(w: Workspace, actor: Actor, r: Receipt, delta: number, reason: string) {
  let lot = w.lots.find((l) => lotMatches(l, r))
  if (!lot) {
    check(delta > 0, "BALANCE")
    lot = {
      id: nextId("LOT", w.lots),
      sku: r.sku,
      skuVersion: r.skuVersion,
      warehouse: r.warehouse,
      lot: r.lot,
      expiry: r.expiry,
      condition: r.condition,
      units: 0,
      version: 0,
    }
    w.lots.unshift(lot)
  }
  check(!w.stock.some((action) => action.lotId === lot.id && action.status === "SUBMITTED"), "OPEN_ITEMS")
  check(lot.units + delta >= 0 && Number.isSafeInteger(lot.units + delta), "BALANCE")
  lot.units += delta
  lot.version++
  w.movements.unshift({
    id: nextId("MOV", w.movements),
    lotId: lot.id,
    delta,
    actor: actor.id,
    created: new Date().toISOString(),
    reason,
  })
  return lot.id
}

function post(w: Workspace, actor: Actor, o: Order, r: Receipt) {
  const delta = validate(w, o, r)
  if (!r.rejected) r.lotId = move(w, actor, r, delta, r.id)
  r.status = "POSTED"
  r.inspector = actor.id
  if (r.rejected) return
  o.status = o.lines.every((l) => remaining(w, o, l) === 0) ? "RECEIVED" : "PARTIALLY_RECEIVED"
  o.residual = undefined
  o.version++
}

export const receipts: Handler = (w, actor, action, payload) => {
  requireRole(actor, "Warehouse")
  if (action === "purchasing.receipt.save") {
    const data = receipt.parse(payload)
    const old = data.id ? find(w.receipts, data.id) : undefined
    const o = find(w.orders, data.order)
    check(!old || (old.status === "DRAFT" && old.order === data.order), "BAD_STATE")
    const item: Receipt = {
      ...data,
      skuVersion: o.lines.find((line) => line.sku === data.sku)?.skuVersion,
      lot: data.lot.toUpperCase(),
      warehouse: o.warehouse,
      version: (old?.version ?? 0) + 1,
      status: "DRAFT",
      id: old?.id ?? nextId("GR", w.receipts),
      created: old?.created ?? new Date().toISOString(),
    }
    validate(w, o, item)
    if (old) Object.assign(old, item, { note: data.note, rejected: data.rejected })
    else w.receipts.unshift(item)
    return { id: item.id, href: "/receipts/" + item.id }
  }
  const { id: target } = z.object({ id }).parse(payload)
  const r = find(w.receipts, target)
  const o = find(w.orders, r.order)
  if (action === "purchasing.receipt.release") {
    const { reason: note } = z.object({ reason }).parse(payload)
    check(r.status === "POSTED" && !r.rejected && r.condition === "QUARANTINED" && !r.releasedBy, "BAD_STATE")
    check(actor.id !== r.inspector, "FORBIDDEN", 403)
    check(r.expiry > today(), "EXPIRED")
    check(!pendingStock(w, r), "OPEN_ITEMS")
    const units = packUnits(w, findLine(o, r))
    check(units, "PACK_MISMATCH")
    const unreturned = r.qty * units - returned(w, r)
    check(unreturned > 0, "BALANCE")
    move(w, actor, r, -unreturned, r.id + " · " + note)
    r.condition = "AVAILABLE"
    r.lotId = move(w, actor, r, unreturned, r.id + " · " + note)
    r.releasedBy = actor.id
  } else {
    check(r.status === "DRAFT", "BAD_STATE")
    if (action === "purchasing.receipt.post") post(w, actor, o, r)
    else if (action === "purchasing.receipt.cancel") {
      z.object({ reason }).parse(payload)
      r.status = "CANCELLED"
    } else throw new DomainError("NOT_FOUND", 404)
  }
  r.version++
  return { id: r.id }
}

function findLine(order: Order, r: Receipt) {
  const line = order.lines.find((l) => l.sku === r.sku)
  check(line, "SKU_MISMATCH")
  return line
}

function checkReturn(w: Workspace, lot: Lot, receipt: string | undefined, delta: number) {
  check(receipt && delta < 0, "RETURN_INVALID")
  const r = find(w.receipts, receipt)
  check(r.status === "POSTED" && !r.rejected && lotMatches(lot, r), "RETURN_INVALID")
  const order = find(w.orders, r.order)
  const units = packUnits(w, findLine(order, r))
  check(order.status !== "CLOSED" && units, "RETURN_INVALID")
  const returned = returns(w, r).reduce((sum, a) => sum - a.delta, 0)
  check(-delta + returned <= r.qty * units, "BALANCE")
}

export const inventory: Handler = (w, actor, action, payload) => {
  requireRole(actor, "Warehouse")
  check(action === "purchasing.stock.request", "NOT_FOUND", 404)
  const data = stock.parse(payload)
  const lot = find(w.lots, data.lotId)
  check(!w.stock.some((a) => a.lotId === lot.id && a.status === "SUBMITTED"), "OPEN_ITEMS")
  check(lot.units + data.delta >= 0 && Number.isSafeInteger(lot.units + data.delta), "BALANCE")
  if (data.kind === "returns") checkReturn(w, lot, data.receipt, data.delta)
  const id = nextId("STK", w.stock)
  w.stock.unshift({
    ...data,
    id,
    lotVersion: lot.version,
    created: new Date().toISOString(),
    author: actor.id,
    status: "SUBMITTED",
    version: 1,
  })
  return { id }
}
