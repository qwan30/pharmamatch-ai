import type { Product, DocRow, SourceDoc } from "../../lib/model"
import { normalize, searchText, validValues } from "./format"
export const gateFields = [
  "sku",
  "name",
  "ingredient",
  "strength",
  "form",
  "route",
  "release",
  "manufacturer",
  "pack",
  "active",
  "source",
] as const
export type GateField = (typeof gateFields)[number]
export function identified(p: Product, supplier: string, sku: string) {
  if (!sku) return false
  const id = normalize(sku)
  return (
    [p.id, p.code].some((value) => normalize(value) === id) ||
    Boolean(
      p.aliases?.some(
        (a) => a.supplier === supplier && a.status === "ACTIVE" && a.version === p.version && normalize(a.value) === id,
      ),
    )
  )
}
function candidateValue(p: Product, field: GateField) {
  if (field === "source") return ""
  if (field === "sku") return p.id
  if (field === "active") return String(p.version)
  return p[field] ?? ""
}
export function gates(row: DocRow, p: Product, supplier: string) {
  const observed = row.observed ?? {}
  const verified = identified(p, supplier, observed.sku)
  return gateFields.map((field, i) => {
    const expected = candidateValue(p, field)
    const actual = field === "source" ? row.source : (observed[field] ?? "")
    const code = "G" + String(i + 1).padStart(2, "0")
    const verdict = () => {
      switch (field) {
        case "sku":
          return verified ? "PASS" : actual ? "CONFLICT" : "NOT_APPLICABLE"
        case "active":
          return p.active && (!row.skuVersion || row.skuVersion === p.version) ? "PASS" : "CONFLICT"
        case "source":
          return actual && row.original ? "PASS" : "UNKNOWN"
        case "pack":
          if (observed.units && String(p.units) !== observed.units) return "CONFLICT"
      }
      if (actual && normalize(expected) !== normalize(actual)) return "CONFLICT"
      if (!expected || (!actual && !verified)) return "UNKNOWN"
      return "PASS"
    }
    return { code, field, expected, actual, verdict: verdict() }
  })
}
export const blocked = (decision: ReturnType<typeof gates>) =>
  decision.some((g) => g.verdict === "CONFLICT" || g.verdict === "UNKNOWN")
export function candidates(row: DocRow, products: Product[], supplier: string) {
  const key = row.observed?.sku || ""
  const name = searchText(row.observed?.name || row.raw).split(" ")[0]
  const exact = key ? products.filter((p) => identified(p, supplier, key)) : []
  if (exact.length) return exact
  return name ? products.filter((p) => searchText(p.name).split(" ")[0] === name) : []
}
export function classify(row: DocRow, products: Product[], doc: Pick<SourceDoc, "kind" | "supplier">) {
  const found = candidates(row, products, doc.supplier)
  const evaluated = found.map((product) => ({ product, result: gates(row, product, doc.supplier) }))
  const valid = evaluated.filter((c) => !blocked(c.result))
  const conflict = evaluated.length && evaluated.every((c) => c.result.some((g) => g.verdict === "CONFLICT"))
  if (conflict) return Object.assign(row, { status: "REJECTED_CONFLICT", reason: "IDENTITY_GATE_FAILED" })
  if (!found.length) return Object.assign(row, { status: "UNMATCHED", reason: "NO_CANDIDATE" })
  if (!validValues(row, doc.kind)) return Object.assign(row, { status: "NEEDS_REVIEW", reason: "MISSING_VALUES" })
  if (
    valid.length === 1 &&
    found.length === 1 &&
    identified(found[0], doc.supplier, row.observed?.sku ?? "") &&
    !row.corrected
  ) {
    return Object.assign(row, {
      status: "AUTO_MATCHED",
      reason: "VERIFIED_IDENTIFIER",
      sku: found[0].id,
      skuVersion: found[0].version,
    })
  }
  return Object.assign(row, {
    status: "NEEDS_REVIEW",
    reason: valid.length === 1 ? "AWAITING_CONFIRMATION" : "INCOMPLETE_IDENTITY",
  })
}
