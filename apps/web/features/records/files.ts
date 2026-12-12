import { createHash } from "node:crypto"
import { parse } from "csv-parse/sync"
import { z } from "zod"
import { check, DomainError } from "../../lib/permissions"
import { maxBytes, productFields } from "./format"
import type { DocRow, SourceDoc, Workspace } from "../../lib/model"
import { readXlsx } from "./xlsx"
import { classify } from "./matching"

export const upload = z.object({
  name: z.string().trim().min(1).max(255),
  data: z
    .string()
    .min(1)
    .max(Math.ceil(maxBytes / 3) * 4),
})
export type SheetRow = { cells: string[]; source: string }
function readCsv(bytes: Buffer): SheetRow[] {
  const data = new TextDecoder("utf-8", { fatal: true }).decode(bytes)
  check(!data.includes("\0"), "INVALID_FILE")
  const raw: unknown = parse(data, { bom: true, skip_empty_lines: true, info: true, max_record_size: 8192, to: 5002 })
  check(Array.isArray(raw), "INVALID_FILE")
  return raw.map(({ record, info }) => ({ cells: record, source: "CSV • " + info.lines }))
}

export function readFile(input: z.infer<typeof upload>, catalog: boolean) {
  const bytes = Buffer.from(input.data, "base64")
  check(bytes.length && bytes.length <= maxBytes && bytes.toString("base64") === input.data, "INVALID_FILE")
  check(/\.(csv|xlsx)$/i.test(input.name), "UNSUPPORTED_FILE")
  const hash = createHash("sha256").update(bytes).digest("hex")
  let sheet: SheetRow[]
  try {
    sheet = /\.xlsx$/i.test(input.name) ? readXlsx(bytes) : readCsv(bytes)
  } catch {
    throw new DomainError("INVALID_FILE")
  }
  check(sheet.length > 1 && sheet.length <= 5001, "ROW_LIMIT")
  const headers = sheet[0].cells.map((s) => s.trim().toLowerCase())
  const allowed: string[] = catalog
    ? [...productFields, "version", "active"]
    : [
        "sku",
        "quantity",
        "price",
        "name",
        "ingredient",
        "strength",
        "form",
        "route",
        "release",
        "manufacturer",
        "pack",
        "units",
      ]
  check(headers.every((h) => allowed.includes(h)) && new Set(headers).size === headers.length, "BAD_HEADERS")
  check(
    catalog
      ? productFields.every((h) => headers.includes(h))
      : headers.includes("quantity") && (headers.includes("sku") || headers.includes("name")),
    "BAD_HEADERS",
  )
  const rows = sheet
    .slice(1)
    .filter((r) => !r.cells.every((s, i) => headers[i] === s.trim().toLowerCase()))
    .map(({ cells, source }) => {
      check(cells.length === headers.length && cells.every((s) => s.length <= 500), "INVALID_FILE")
      const values: Record<string, string> = Object.fromEntries(headers.map((h, i) => [h, cells[i].trim()]))
      return { values, source, original: headers.map((k, i) => k + "=" + cells[i]).join(" | ") }
    })
  check(rows.length, "ROW_LIMIT")
  return { hash, rows }
}

function positive(value: string | undefined, maximum: number, grouped = false) {
  if (!value) return null
  const text = grouped && /^\d{1,3}(?:\.\d{3})+$/.test(value) ? value.replaceAll(".", "") : value
  return /^\d+$/.test(text) && Number(text) > 0 && Number(text) <= maximum ? Number(text) : null
}
export function extract(
  w: Workspace,
  rows: ReturnType<typeof readFile>["rows"],
  doc: Pick<SourceDoc, "supplier" | "kind">,
) {
  return rows.map(({ values, source, original }, i) => {
    const row: DocRow = {
      id: String(i + 1),
      raw: values.name || values.sku || "—",
      source,
      original,
      observed: values,
      quantity: positive(values.quantity, 100000),
      price: positive(values.price, 1000000000, true),
      status: "NEEDS_REVIEW",
      reason: "",
      version: 1,
      notes: [],
    }
    classify(row, w.products, doc)
    return row
  })
}
