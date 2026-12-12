import type { Demand, Invoice, Lot, Offer, Order, OrderLine, Product, Receipt, Workspace } from "@/lib/model"
import { check } from "@/lib/permissions"

export function today(days = 0) {
  return new Date(Date.now() + (days * 24 + 7) * 3600000).toISOString().slice(0, 10)
}

type Amount = { qty: number; price: number }
export function totals(lines: Amount[]) {
  let subtotal = 0n
  for (const { price, qty } of lines) {
    check(
      Number.isSafeInteger(qty) && Number.isSafeInteger(price) && qty >= 0 && price >= 0,
      "AMOUNT_INVALID",
    )
    subtotal += BigInt(qty) * BigInt(price)
  }
  const tax = (subtotal + 10n) / 20n
  check(subtotal + tax <= BigInt(Number.MAX_SAFE_INTEGER), "AMOUNT_INVALID")
  return { subtotal: Number(subtotal), tax: Number(tax), total: Number(subtotal + tax) }
}

export function estimate(lines: Amount[]) {
  try {
    return totals(lines)
  } catch {
    return null
  }
}

export function eligible(w: Workspace, offer: Offer, qty: number) {
  const product = w.products.find((p) => p.id === offer.sku)
  return Boolean(
    product?.active &&
    product.units > 0 &&
    (offer.skuVersion === undefined || offer.skuVersion === product.version) &&
    w.suppliers.some((s) => s.id === offer.supplier && s.active) &&
    offer.until >= today() &&
    offer.price > 0 &&
    Number.isSafeInteger(qty) &&
    qty >= Math.max(1, offer.moq) &&
    qty <= offer.available &&
    Number.isSafeInteger(qty * product.units),
  )
}

export function isParticipant(order: Order, actorId: string): boolean {
  return order.author === actorId || !!order.history?.some((h) => h.status === "DRAFT" && h.actor === actorId)
}

export function validOrder(w: Workspace, order: Order) {
  const amounts = estimate(order.lines)
  return (
    order.lines.length > 0 &&
    amounts?.total === order.total &&
    amounts?.tax === order.tax &&
    amounts?.subtotal === order.subtotal &&
    w.warehouses.some((s) => s.id === order.warehouse && s.active) &&
    new Set(order.lines.map((row) => row.sku)).size === order.lines.length &&
    order.lines.every((line) => {
      const offer = w.offers.find((o) => o.id === line.offer)
      const product = w.products.find((p) => p.id === line.sku)
      return (
        offer &&
        offer.supplier === order.supplier &&
        offer.sku === line.sku &&
        product?.version === line.skuVersion &&
        (line.units === undefined || line.units === product.units) &&
        offer.version === line.offerVersion &&
        offer.price === line.price &&
        eligible(w, offer, line.qty)
      )
    })
  )
}

export function demandLeft(w: Workspace, request: Demand) {
  const allocated = w.orders
    .filter((o) => o.request === request.id && o.status !== "CANCELLED")
    .flatMap((o) => o.lines)
  return request.lines.map(({ sku, qty }) => ({
    sku,
    qty: qty - allocated.filter((line) => line.sku === sku).reduce((sum, line) => sum + line.qty, 0),
  }))
}

export function productAt(w: Workspace, id: string, version?: number) {
  const product = w.products.find((p) => p.id === id)
  if (!product || version === undefined || product.version === version) return product
  for (const snapshot of product.history) {
    const revision = JSON.parse(snapshot) as Product
    if (revision.id === id && revision.version === version) return { ...revision, history: [] }
  }
}

export function packUnits(w: Workspace, line: OrderLine) {
  return line.units ?? productAt(w, line.sku, line.skuVersion)?.units
}

export function lotMatches(lot: Lot, r: Receipt) {
  return (
    lot.warehouse === r.warehouse &&
    lot.sku === r.sku &&
    lot.skuVersion === r.skuVersion &&
    lot.lot === r.lot &&
    lot.expiry === r.expiry &&
    lot.condition === r.condition
  )
}

export function available(lot: Lot) {
  return lot.condition === "AVAILABLE" && lot.expiry > today() ? lot.units : 0
}

export function posted(w: Workspace, order: Order, sku: string) {
  return w.receipts.filter(
    (r) => r.order === order.id && r.sku === sku && !r.rejected && r.status === "POSTED",
  )
}

export function received(w: Workspace, order: Order, sku: string) {
  return posted(w, order, sku).reduce((sum, r) => sum + r.qty, 0)
}

export function remaining(w: Workspace, order: Order, line: OrderLine) {
  const cancelled = order.residual?.by ? (order.residual.lines.find((l) => l.sku === line.sku)?.qty ?? 0) : 0
  return line.qty - received(w, order, line.sku) - cancelled
}

export function credits(invoice: Invoice) {
  return invoice.credits?.reduce((sum, c) => sum + c.units, 0) ?? 0
}
export function netInvoiceTotal(invoice: Invoice, units: number, correction = 0) {
  const gross = BigInt(invoice.qty) * BigInt(units)
  const due = gross - BigInt(credits(invoice) + correction)
  if (!gross || due < 0n) return undefined
  return Number((BigInt(invoice.total) * due + gross / 2n) / gross)
}
export function billedUnits(w: Workspace, order: Order, line: OrderLine) {
  const units = packUnits(w, line)
  if (!units) return 0
  return w.invoices
    .filter((i) => i.order === order.id && i.sku === line.sku && i.status === "ACCEPTED")
    .reduce((sum, i) => sum + i.qty * units - credits(i), 0)
}

export function billed(w: Workspace, order: Order, sku: string) {
  const line = order.lines.find((l) => l.sku === sku)
  const units = line && packUnits(w, line)
  return line && units ? billedUnits(w, order, line) / units : 0
}

export function returns(w: Workspace, r: Receipt) {
  return w.stock.filter((a) => a.kind === "returns" && a.receipt === r.id)
}

export function returned(w: Workspace, r: Receipt) {
  return returns(w, r)
    .filter((a) => a.status === "APPROVED")
    .reduce((sum, a) => sum - a.delta, 0)
}

export function acceptedUnits(w: Workspace, o: Order, line: OrderLine) {
  const units = packUnits(w, line)
  if (!units) return 0
  return posted(w, o, line.sku)
    .filter((r) => r.condition === "AVAILABLE")
    .reduce((sum, r) => sum + r.qty * units - returned(w, r), 0)
}

export function accepted(w: Workspace, o: Order, line: OrderLine) {
  const units = packUnits(w, line)
  return units ? acceptedUnits(w, o, line) / units : 0
}

export function creditOptions(w: Workspace, i: Invoice) {
  const o = w.orders.find((order) => order.id === i.order)
  const line = o?.lines.find((l) => l.sku === i.sku)
  const units = line && packUnits(w, line)
  if (
    !o ||
    !line ||
    !units ||
    o.status === "CLOSED" ||
    i.price !== line.price ||
    i.qty > line.qty ||
    !["ACCEPTED", "EXCEPTION"].includes(i.status)
  )
    return []
  const receipts = posted(w, o, i.sku)
  if (receipts.some((r) => pendingStock(w, r))) return []
  const net = i.qty * units - credits(i)
  const gap = billedUnits(w, o, line) - acceptedUnits(w, o, line)
  if (i.status === "EXCEPTION" && gap > 0) return []
  const shortage = gap + (i.status === "ACCEPTED" ? 0 : net)
  if (shortage <= 0 || net <= 0) return []
  const applied = w.invoices
    .filter((x) => x.status !== "REJECTED" && x.order === i.order && x.sku === i.sku)
    .flatMap((x) => x.credits ?? [])
  return receipts
    .filter((r) => r.condition === "AVAILABLE")
    .flatMap((r) => returns(w, r))
    .filter((a) => a.status === "APPROVED")
    .map((a) => ({
      stock: a.id,
      receipt: a.receipt,
      limit: Math.min(
        net,
        shortage,
        -a.delta - applied.filter((c) => c.stock === a.id).reduce((n, c) => n + c.units, 0),
      ),
    }))
    .filter((option) => option.limit > 0)
}

export function pendingStock(w: Workspace, r: Receipt) {
  const lotId = r.lotId ?? w.lots.find((l) => lotMatches(l, r))?.id
  return w.stock.some((a) => a.lotId === lotId && a.status === "SUBMITTED")
}

export function canClose(w: Workspace, o: Order) {
  return (
    o.status === "RECEIVED" &&
    !w.receipts.some((r) => r.order === o.id && (r.status === "DRAFT" || pendingStock(w, r))) &&
    !w.invoices.some((i) => i.order === o.id && i.status !== "ACCEPTED" && i.status !== "REJECTED") &&
    o.lines.every((line) => {
      const units = packUnits(w, line)
      return (
        !!units &&
        remaining(w, o, line) === 0 &&
        posted(w, o, line.sku).every(
          (r) => r.condition === "AVAILABLE" || r.qty * units === returned(w, r),
        ) &&
        acceptedUnits(w, o, line) === billedUnits(w, o, line)
      )
    })
  )
}

export function normalNumber(value: string) {
  return value.normalize("NFKC").replace(/\s+/gu, "").toUpperCase()
}

export function duplicateInvoice(w: Workspace, order: Order, number: string, id?: string) {
  return w.invoices.some(
    (i) =>
      i.id !== id &&
      i.status !== "REJECTED" &&
      (normalNumber(i.number) === normalNumber(number) ||
        i.credits?.some((c) => normalNumber(c.reference) === normalNumber(number))) &&
      w.orders.some((o) => o.id === i.order && o.supplier === order.supplier),
  )
}

export function issueFor(w: Workspace, invoice: Invoice) {
  const o = w.orders.find((o) => o.id === invoice.order)
  if (!o || !["DISPATCHED", "PARTIALLY_RECEIVED", "RECEIVED"].includes(o.status)) return "NO_PO_LINK"
  if (!o.dispatchRef) return "MISSING_EVIDENCE"
  if (duplicateInvoice(w, o, invoice.number, invoice.id)) return "INVOICE_DUPLICATE"
  const line = o.lines.find((l) => l.sku === invoice.sku)
  if (!line) return "SKU_MISMATCH"
  if (invoice.source) {
    const doc = w.documents.find((d) => d.id === invoice.source)
    if (!doc?.confirmed || doc.kind !== "SUPPLIER_INVOICE" || doc.status !== "APPLIED")
      return "MISSING_EVIDENCE"
    if (doc.supplier !== o.supplier) return "SUPPLIER_MISMATCH"
    const row = doc.rows.find(
      (r) => r.sku === invoice.sku && ["AUTO_MATCHED", "MANUAL_MATCHED"].includes(r.status),
    )
    if (!row) return "SKU_MISMATCH"
    if (row.skuVersion !== line.skuVersion) return "PACK_MISMATCH"
  }
  const units = packUnits(w, line)
  if (!units) return "PACK_MISMATCH"
  if (invoice.qty > line.qty) return "QTY_OVER_PO"
  const receipts = posted(w, o, line.sku)
  if (receipts.some((r) => pendingStock(w, r))) return "RETURN_PENDING"
  const eligible = acceptedUnits(w, o, line)
  const net = invoice.qty * units - credits(invoice)
  if (net > eligible) {
    if (receipts.some((r) => r.condition === "QUARANTINED")) return "QUARANTINE_PENDING"
    return receipts.length ? "QTY_OVER_RECEIPT" : "NO_ELIGIBLE_RECEIPT"
  }
  if (net + billedUnits(w, o, line) > eligible) return "ALREADY_BILLED"
  if (invoice.price !== line.price) return "UNIT_PRICE_VARIANCE"
  if (estimate([invoice])?.total !== invoice.total) return "TOTAL_VARIANCE"
  return undefined
}
