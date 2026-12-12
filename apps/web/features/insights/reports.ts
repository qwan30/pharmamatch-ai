import type { Workspace, Order } from "@/lib/model"
export const views = ["orders", "inventory", "matching", "usage"] as const
export type ReportView = (typeof views)[number]
export type Filter = {
  view: ReportView
  from: string
  to: string
  warehouse: string
  supplier: string
  status: string
}
export const initial: Filter = { view: "orders", from: "", to: "", warehouse: "", supplier: "", status: "" }
export const dateKey = (stamp: string) =>
  stamp.length === 10 ? stamp : new Date(new Date(stamp).valueOf() + 7 * 3600000).toISOString().slice(0, 10)
export const isCommitted = (order: Order) =>
  ["APPROVED", "DISPATCHED", "PARTIALLY_RECEIVED", "RECEIVED", "CLOSED"].includes(order.status)
export const isOpen = (order: Order) =>
  ["SUBMITTED", "APPROVED", "DISPATCHED", "PARTIALLY_RECEIVED", "RECEIVED"].includes(order.status)
export function within(stamp: string, from: string, to: string) {
  const day = dateKey(stamp)
  return (!from || from <= day) && (!to || day <= to)
}
export type ReportRow = { id: string; href?: string; day: string; status: string; cells: (string | number)[] }
export function reportRows(w: Workspace, f: Filter): ReportRow[] {
  const supplier = (id: string) => !f.supplier || id === f.supplier
  const warehouse = (id: string) => !f.warehouse || id === f.warehouse
  const status = (key: string) => !f.status || key === f.status
  const date = (stamp: string) => within(stamp, f.from, f.to)
  switch (f.view) {
    case "orders":
      return w.orders
        .filter((o) => supplier(o.supplier) && warehouse(o.warehouse) && date(o.created) && status(o.status))
        .map((o) => ({
          id: o.id,
          href: "/purchase-orders/" + o.id,
          day: dateKey(o.created),
          status: o.status,
          cells: [
            o.title,
            w.suppliers.find((s) => s.id === o.supplier)?.name ?? o.supplier,
            o.warehouse,
            o.subtotal,
            o.tax,
            o.total,
          ],
        }))
    case "inventory":
      return w.lots
        .filter((l) => warehouse(l.warehouse) && date(l.expiry) && status(l.condition))
        .map((l) => ({
          id: l.id,
          href: "/inventory/lots",
          day: dateKey(l.expiry),
          status: l.condition,
          cells: [l.sku, l.warehouse, l.lot, l.units],
        }))
    case "matching":
      return w.documents
        .filter((d) => supplier(d.supplier) && date(d.created) && status(d.status))
        .map((d) => ({
          id: d.id,
          href: "/documents/" + d.id,
          day: dateKey(d.created),
          status: d.status,
          cells: [
            d.name,
            d.supplier,
            d.rows.length,
            d.rows.filter((r) => r.status === "AUTO_MATCHED").length,
            d.rows.filter((r) => ["NEEDS_REVIEW", "REJECTED_CONFLICT", "UNMATCHED"].includes(r.status)).length,
          ],
        }))
    case "usage":
      return w.audit
        .filter(
          (a) =>
            a.action.startsWith("insights.") && a.action !== "insights.export" && date(a.time) && status(a.action),
        )
        .map((a) => ({
          id: a.id,
          href: "/audit",
          day: dateKey(a.time),
          status: a.action,
          cells: [a.actor, a.target],
        }))
  }
}
export type Translator = (en: string, vi: string) => string
export function columns(view: ReportView, t: Translator) {
  const base = [
    "ID",
    view === "inventory" ? t("Expiry", "Hạn dùng") : t("Date", "Ngày"),
    view === "usage" ? t("Action", "Thao tác") : t("Status", "Trạng thái"),
  ]
  const supplier = t("Supplier", "Nhà cung cấp"),
    warehouse = t("Warehouse", "Kho")
  const extra = {
    orders: [
      t("Order title", "Tên đơn"),
      supplier,
      warehouse,
      t("Net (VND)", "Trước thuế (VND)"),
      t("Tax (VND)", "Thuế (VND)"),
      t("Total (VND)", "Tổng (VND)"),
    ],
    inventory: ["SKU", warehouse, t("Lot", "Lô"), t("Base units", "Đơn vị cơ sở")],
    matching: [
      t("Document", "Tài liệu"),
      supplier,
      t("Rows", "Dòng"),
      t("Automatic", "Tự động"),
      t("Unresolved", "Chưa xử lý"),
    ],
    usage: [t("Actor", "Người thực hiện"), t("Target", "Đối tượng")],
  }
  return [...base, ...extra[view]]
}
function cell(value: string | number) {
  if (typeof value === "number") return String(value)
  const escaped = value.replaceAll('"', '""')
  return '"' + (/^[\t\r\n]|^\s*[=+@\-＝＋＠－]/u.test(escaped) ? "'" : "") + escaped + '"'
}
export function csv(w: Workspace, f: Filter, locale: "en" | "vi") {
  const rows = reportRows(w, f)
  const header = ["SIMULATION", ...columns(f.view, (en, vi) => (locale === "vi" ? vi : en))]
  return (
    "\uFEFF" +
    [header, ...rows.map((row) => [w.name, row.id, row.day, row.status, ...row.cells])]
      .map((line) => line.map(cell).join(","))
      .join("\r\n")
  )
}
