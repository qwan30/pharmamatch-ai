import { createHash } from "node:crypto"
import type { DocRow, Product } from "@/lib/model"
import { classify, identified, gates, candidates, blocked, gateFields } from "@/features/records/matching"
import { normalize, validValues, searchText } from "@/features/records/format"
import type { Evaluation, EvaluationCase } from "./evaluation"

const catalog: Product[] = [
  {
    id: "SYN-PM-0101",
    code: "SUP-A-0101",
    name: "Pana Example Extra",
    strength: "500 mg + 65 mg",
    ingredient: "Paracetamol + Caffeine",
    pack: "H100",
    units: 100,
    form: "Tablet",
    manufacturer: "Lotus Labs",
    route: "Oral",
    release: "Immediate",
    active: true,
    version: 1,
    category: "Medicine",
    history: [],
  },
  {
    id: "SYN-PM-0103",
    code: "SUP-A-0103",
    name: "Para Example",
    strength: "650 mg",
    ingredient: "Paracetamol",
    pack: "H100",
    units: 100,
    form: "Tablet",
    manufacturer: "Lotus Labs",
    route: "Oral",
    release: "Immediate",
    active: true,
    version: 1,
    category: "Medicine",
    history: [],
  },
]
const samples: [string, string, string, string, EvaluationCase["slice"], string | null][] = [
  ["SUP-A-0101", "Pana Example Extra", "500 mg + 65 mg", "H100", "exact", "SYN-PM-0101"],
  ["SUP-A-0103", "Para Example", "650 mg", "H100", "exact", "SYN-PM-0103"],
  ["SUP-A-0101", "PANA EXAMPLE EXTRA", "500 mg + 65 mg", "H100", "noise", "SYN-PM-0101"],
  ["SUP-A-0103", "Para  Example", "650  mg", "H100", "noise", "SYN-PM-0103"],
  ["SUP-A-0103", "Para Example", "500 mg", "H100", "conflict", null],
  ["SUP-A-0101", "Pana Example Extra", "500 mg + 65 mg", "H50", "conflict", null],
  ["SUP-A-0101", "Pana Example Extra", "500 mg + 65 mg", "H100", "missing", null],
  ["", "Para Example", "650 mg", "H100", "missing", null],
]
function compare(
  [code, name, strength, pack, slice, expected]: (typeof samples)[number],
  index: number,
): EvaluationCase {
  const evidence = [name, strength, pack].join(" · ")
  const row: DocRow = {
    id: String(index + 1),
    version: 1,
    raw: evidence,
    original: evidence,
    price: 95000,
    quantity: 20,
    status: "UNMATCHED",
    source: slice === "missing" && code ? "" : "A" + (index + 1),
    observed: { sku: code, name, strength, pack },
    notes: [],
    reason: "",
  }
  const baseline = catalog.find((p) => p.code === code)?.id ?? null
  classify(row, catalog, { kind: "SUPPLIER_QUOTE", supplier: "SUP-1001" })
  const candidate = row.status === "AUTO_MATCHED" ? (row.sku ?? null) : null
  return { code, evidence, slice, expected, baseline, candidate, reason: row.reason }
}
const digest = (value: string) => createHash("sha256").update(value).digest("hex")
export function evaluate(id: string): Evaluation {
  const code = digest(
    [compare, classify, gates, candidates, blocked, identified, normalize, validValues, searchText]
      .map((f) => f.toString())
      .join("\n") + JSON.stringify(gateFields),
  )
  return {
    id,
    at: new Date().toISOString(),
    dataset: digest(JSON.stringify({ catalog, samples })),
    code,
    cases: samples.map(compare),
  }
}
