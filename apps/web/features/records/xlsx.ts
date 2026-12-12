import { unzipSync } from "fflate"
import { XMLParser, XMLValidator } from "fast-xml-parser"
import { z } from "zod"
import { check } from "../../lib/permissions"
import type { SheetRow } from "./files"

const parser = new XMLParser({
  ignoreAttributes: false,
  attributeNamePrefix: "@",
  removeNSPrefix: true,
  parseTagValue: false,
  trimValues: false,
  processEntities: false,
  isArray: (tag) => ["si", "row", "c"].includes(tag),
})
const plain = z.union([z.string(), z.object({ "#text": z.string() }).transform((v) => v["#text"])])
const text = z.object({ t: plain })
const strings = z.object({ sst: z.object({ si: z.array(text).max(80000) }) })
const cell = z.object({
  "@r": z.string().regex(/^[A-Z][1-9]\d{0,6}$/),
  "@t": z.string().optional(),
  v: z.string().optional(),
  is: text.optional(),
  f: z.unknown().optional(),
})
const sheet = z.object({
  worksheet: z.object({
    sheetData: z.object({
      row: z
        .array(z.object({ "@r": z.string().regex(/^[1-9]\d{0,6}$/), c: z.array(cell).max(26).default([]) }))
        .max(5001),
    }),
  }),
})
function value(c: z.infer<typeof cell>, shared: string[]) {
  if (c.f !== undefined) return "=" + (typeof c.f === "string" ? c.f : "")
  if (c["@t"] === "s") {
    const index = Number(c.v)
    check(Number.isInteger(index) && shared[index] !== undefined, "INVALID_FILE")
    return shared[index]
  }
  if (c["@t"] === "inlineStr") return c.is?.t ?? ""
  check(["n", "str", ""].includes(c["@t"] ?? ""), "INVALID_FILE")
  return c.v ?? ""
}
export function readXlsx(input: Buffer): SheetRow[] {
  check(input.readUInt32LE() === 0x04034b50, "INVALID_FILE")
  let size = 0
  const names = new Set<string>()
  const parts = unzipSync(input, {
    filter: (entry) => {
      size += entry.originalSize
      check(
        size <= 12 * 1024 * 1024 &&
          entry.originalSize <= entry.size * 100 &&
          names.size < 250 &&
          !names.has(entry.name),
        "INVALID_FILE",
      )
      check(
        !/(?:\.\.|\\|^\/|vba|externalLinks|embeddings|activex|macrosheets|connections|queryTables)/i.test(entry.name),
        "INVALID_FILE",
      )
      check(/(\.xml|\.rels|\/)$/i.test(entry.name), "INVALID_FILE")
      names.add(entry.name)
      return !entry.name.endsWith("/")
    },
  })
  const tables = Object.keys(parts).filter((k) => /^xl\/worksheets\/[^/]+\.xml$/i.test(k))
  check(tables.length === 1 && parts["[Content_Types].xml"] && parts["xl/workbook.xml"], "INVALID_FILE")
  const decoder = new TextDecoder("utf-8", { fatal: true })
  const xml = new Map<string, string>()
  for (const [name, bytes] of Object.entries(parts)) {
    const source = decoder.decode(bytes)
    check(
      !/<!DOCTYPE|<!ENTITY|TargetMode\s*=\s*["']External|macroEnabled|vbaProject|<externalReferences|state\s*=\s*["'](?:very)?hidden/i.test(
        source,
      ),
      "INVALID_FILE",
    )
    if (name === tables[0] || name === "xl/sharedStrings.xml") {
      check(XMLValidator.validate(source) === true, "INVALID_FILE")
      xml.set(name, source)
    }
  }
  const sst = xml.get("xl/sharedStrings.xml")
  const shared = sst ? strings.parse(parser.parse(sst)).sst.si.map((s) => s.t) : []
  const data = sheet.parse(parser.parse(xml.get(tables[0])!)).worksheet.sheetData.row
  const rows: SheetRow[] = []
  let previous = 0
  for (const row of data) {
    const n = Number(row["@r"])
    check(n > previous, "INVALID_FILE")
    previous = n
    const cells: string[] = Array(rows[0]?.cells.length ?? 0).fill("")
    const seen = new Set<number>()
    for (const c of row.c) {
      const ref = c["@r"]
      const i = ref.charCodeAt(0) - 65
      check(!seen.has(i) && ref.slice(1) === row["@r"], "INVALID_FILE")
      seen.add(i)
      cells[i] = value(c, shared)
    }
    if (cells.some(Boolean)) {
      check(cells.every((v) => typeof v === "string") && Object.keys(cells).length === cells.length, "INVALID_FILE")
      rows.push({ cells, source: "1 • A" + n + ":" + String.fromCharCode(64 + cells.length) + n })
    }
  }
  return rows
}
