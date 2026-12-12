import type { Actor, DocRow, Product, SourceDoc } from "../../lib/model"
import { hasRole } from "../../lib/permissions"
export const maxBytes = 25 * 1024 * 1024
export const productFields = [
  "id",
  "name",
  "ingredient",
  "strength",
  "form",
  "manufacturer",
  "pack",
  "units",
  "code",
  "category",
  "route",
  "release",
] as const
export const kinds = ["SUPPLIER_QUOTE", "PURCHASE_LIST", "SUPPLIER_INVOICE"] as const
export const excludedReasons = [
  "CONFLICT_UNRESOLVED",
  "UNKNOWN_IDENTITY",
  "DUPLICATE_ROW",
  "NON_PRODUCT",
  "MISSING_VALUES",
] as const
export const resolved = (row: DocRow) => row.status === "AUTO_MATCHED" || row.status === "MANUAL_MATCHED"
export const unresolved = (row: DocRow) => row.status !== "EXCLUDED" && !resolved(row)
export const activeDoc = (doc: SourceDoc) => doc.status === "READY" || doc.status === "NEEDS_REVIEW"
export const currentDate = () => new Date().toISOString().slice(0, 10)
export const normalize = (s: string) => s.trim().replace(/\s+/g, " ").toUpperCase()
export const searchText = (s: string) => normalize(s).normalize("NFD").replace(/\p{M}/gu, "").replaceAll("Đ", "D")
export const matches = (query: string, ...values: (string | number | undefined)[]) =>
  searchText(values.join(" ")).includes(searchText(query))
export const productMatches = (q: string, p: Product) => matches(q, ...productFields.map((k) => p[k]))
export function csv(rows: (string | number | null | undefined)[][]) {
  return rows
    .map((row) =>
      row
        .map((value) => {
          if (typeof value === "number") return value
          const text = String(value ?? "")
          return '"' + (/^(?:[\x00-\x1f]|\s*[=+@-])/.test(text) ? "'" : "") + text.replaceAll('"', '""') + '"'
        })
        .join(","),
    )
    .join("\r\n")
}
export const validValues = (row: DocRow, kind: SourceDoc["kind"]) =>
  Boolean(row.quantity && (kind === "PURCHASE_LIST" || row.price))

export function criticalRow(row: DocRow) {
  return !!(
    row.critical ||
    row.escalated ||
    row.status === "REJECTED_CONFLICT" ||
    row.reason === "STALE_PRODUCT" ||
    (row.corrected && row.evidence)
  )
}
export function mayReview(actor: Actor, row: DocRow, decision?: string) {
  const qualified = hasRole(actor, "Catalog") || (hasRole(actor, "Reviewer") && actor.qualified === true)
  if (criticalRow(row)) return qualified
  if (!hasRole(actor, "Buyer", "Reviewer")) return false
  if (decision === "correct") return row.evidence ? qualified : hasRole(actor, "Reviewer")
  return true
}
export function projectReviewDocuments(docs: SourceDoc[], redacted: SourceDoc[] = []): SourceDoc[] {
  const summaries = new Map(redacted.map((d) => [d.id, d]))
  return docs.flatMap((doc) => {
    const summary = summaries.get(doc.id)
    const rows = activeDoc(doc) ? doc.rows.filter(criticalRow) : []
    if (!rows.length) return summary ? [summary] : []
    if (!summary) return [{ ...doc, name: doc.id, hash: "", target: undefined, rows }]
    if (!summary.rows.length) return [{ ...summary, rows }]
    const evidence = new Map(rows.map((r) => [r.id, r]))
    return [{ ...summary, rows: summary.rows.map((r) => evidence.get(r.id) ?? r) }]
  })
}
export function reviewRoute(docs: SourceDoc[], task: string) {
  const boundary = task.lastIndexOf("-")
  const doc = docs.find((d) => d.id === task.slice(0, boundary))
  const row = doc?.rows.find((r) => r.id === task.slice(boundary + 1))
  return doc && row ? { doc, row } : undefined
}
export function sourceAmounts(row: DocRow, kind: SourceDoc["kind"]) {
  if (row.evidence || row.corrected || validValues(row, kind)) return null
  const quantity =
    row.quantity ?? Number(/^(\d+)\s*(?:packs?|boxes|box|hộp|gói)$/iu.exec(row.observed?.quantity ?? "")?.[1])
  if (!Number.isSafeInteger(quantity) || quantity <= 0 || quantity > 100000) return null
  if (kind === "PURCHASE_LIST") return { quantity, price: null }
  const rawPrice = /^(\d+|\d{1,3}(?:[. ]\d{3})+)\s*(?:VND|VNĐ|₫)?$/iu.exec(row.observed?.price ?? "")?.[1]
  const price = row.price ?? Number(rawPrice?.replaceAll(/[. ]/g, ""))
  if (!Number.isSafeInteger(price) || price <= 0 || price > 1000000000) return null
  return { quantity, price }
}
