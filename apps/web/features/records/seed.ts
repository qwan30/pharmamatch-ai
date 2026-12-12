import { createHash } from "node:crypto"
import type { Product, SourceDoc, Supplier, DocRow } from "../../lib/model"
import { classify } from "./matching"
import { unresolved } from "./format"
export function seedDocuments(products: Product[], suppliers: Supplier[]): SourceDoc[] {
  const [pana, amox] = products
  const supplier = suppliers[0].id
  const sku = "SUP-A-0101"
  if (!pana.aliases?.some((a) => a.value === sku))
    pana.aliases = [
      ...(pana.aliases ?? []),
      { supplier, value: sku, proposer: "synthetic-v1", status: "ACTIVE", version: pana.version },
    ]
  function line(
    id: string,
    raw: string,
    quantity: number,
    price: number,
    observed: Record<string, string>,
    evidence?: Record<string, string>,
  ): DocRow {
    return {
      id,
      raw,
      quantity,
      price,
      source: "A" + (Number(id) + 1) + ":D" + (Number(id) + 1),
      original: [observed.sku, raw, quantity, price].join(" | "),
      status: "NEEDS_REVIEW",
      observed,
      evidence,
      reason: "",
      version: 1,
      notes: [],
    }
  }
  const template = () =>
    line("1", "PANA EXAMPLE EXTRA 500/65 H100", 20, 95000, {
      sku,
      name: pana.name,
      pack: pana.pack,
      strength: pana.strength,
    })
  function make(id: string, name: string, kind: SourceDoc["kind"], minutes: number, rows: DocRow[]): SourceDoc {
    const hash = createHash("sha256")
      .update(JSON.stringify([kind, rows]))
      .digest("hex")
    rows.forEach((r) => classify(r, products, { kind, supplier }))
    return {
      id,
      name,
      kind,
      supplier,
      created: new Date(Date.now() - minutes * 60000).toISOString(),
      rows,
      hash,
      version: 1,
      confirmed: true,
      run: 1,
      status: rows.some(unresolved) ? "NEEDS_REVIEW" : "READY",
    }
  }
  const quote = make("DOC-1001", "Quotation-A-0101.xlsx", "SUPPLIER_QUOTE", 11, [
    template(),
    line(
      "2",
      "AMOX EXAMPLE 500 H100",
      30,
      120000,
      { name: amox.name, strength: amox.strength, pack: amox.pack },
      {
        source: "2 • A3:H3",
        sku: amox.id,
        manufacturer: amox.manufacturer,
        ingredient: amox.ingredient,
        form: amox.form,
        route: amox.route ?? "",
        release: amox.release ?? "",
      },
    ),
    line("3", "PARA EXAMPLE 500MG H100", 50, 65000, { strength: "500 mg", units: "100" }),
    line("4", "VIT EXAMPLE C 500", 15, 45000, { strength: "500 mg" }),
  ])
  const list = make("DOC-1002", "Replenishment-0101.csv", "PURCHASE_LIST", 57, [template()])
  const invoice = make("DOC-1003", "Invoice-0101.pdf", "SUPPLIER_INVOICE", 240, [template()])
  const failed = make("DOC-1004", "Quotation-A-0102.csv", "SUPPLIER_QUOTE", 360, [
    line("1", amox.name, 12, 120000, { sku: amox.id }),
  ])
  return [quote, list, invoice, { ...failed, status: "FAILED", issue: "INTERRUPTED" }]
}
