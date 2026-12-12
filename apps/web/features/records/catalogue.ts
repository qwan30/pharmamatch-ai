import { z } from "zod"
import { check, find, nextId, requireRole, DomainError } from "../../lib/permissions"
import type { Handler, Product, Workspace } from "../../lib/model"
import { activeDoc, normalize } from "./format"
import { readFile, upload } from "./files"
import { today } from "../purchasing/calculations"
import { identified } from "./matching"

const field = z
  .string()
  .trim()
  .min(1)
  .max(160)
  .refine((value) => !["UNKNOWN", "N/A", "?", "—", "-", "KHÔNG RÕ"].includes(normalize(value)))
const token = z
  .string()
  .trim()
  .toUpperCase()
  .regex(/^[A-Z0-9][A-Z0-9_.-]{0,59}$/)
const schema = z.object({
  id: token,
  name: field,
  ingredient: field,
  strength: field,
  form: field,
  manufacturer: field,
  pack: field,
  units: z.int().positive().max(1000000),
  code: token,
  category: field,
  route: field,
  release: field,
})
function collision(products: Product[], p: Pick<Product, "id" | "code">) {
  const keys = [normalize(p.id), normalize(p.code)]
  return products.some((q) =>
    [q.id, q.code, ...(q.aliases ?? []).filter((a) => a.status === "ACTIVE").map((a) => a.value)].some((k) =>
      keys.includes(normalize(k)),
    ),
  )
}
function initial(p: z.infer<typeof schema>): Product {
  return { ...p, active: true, version: 1, history: [] }
}
function preview(w: Workspace, payload: unknown) {
  const input = upload.parse(payload)
  const file = readFile(input, true)
  const seen = new Set<string>()
  const rows = file.rows.map(({ values }) => {
    const data = { ...values, units: Number(values.units) || 0 }
    const parsed = schema.safeParse(data)
    const product = initial(
      parsed.success
        ? parsed.data
        : {
            id: values.id,
            name: values.name,
            ingredient: values.ingredient,
            strength: values.strength,
            form: values.form,
            manufacturer: values.manufacturer,
            pack: values.pack,
            units: data.units,
            code: values.code,
            category: values.category,
            route: values.route,
            release: values.release,
          },
    )
    const error = !parsed.success
      ? "INVALID_PRODUCT"
      : collision(w.products, product) || seen.has(product.id) || seen.has(product.code)
        ? "DUPLICATE_CODE"
        : undefined
    if (!error) {
      seen.add(product.id)
      seen.add(product.code)
    }
    return { product, error, committed: false }
  })
  const id = nextId("IMP", w.imports)
  w.imports.unshift({ id, filename: input.name, rows })
  return { id, href: "/catalog/imports/" + id }
}
function commit(w: Workspace, payload: unknown) {
  const input = z.object({ id: field, rows: z.array(z.int().nonnegative()).min(1).max(5000) }).parse(payload)
  const batch = find(w.imports, input.id)
  const selected = Array.from(new Set(input.rows)).map((index) => batch.rows[index])
  for (const row of selected) {
    check(row && !row.error, "INVALID_PRODUCT")
    if (!row.committed) check(!collision(w.products, row.product), "DUPLICATE_CODE")
  }
  for (const row of selected) {
    if (!row.committed) w.products.unshift(structuredClone(row.product))
    row.committed = true
  }
  return { id: batch.id }
}
function invalidate(w: Workspace, p: Product) {
  for (const doc of w.documents.filter(activeDoc)) {
    for (const row of doc.rows.filter((r) => r.sku === p.id)) {
      row.status = "NEEDS_REVIEW"
      row.reason = "STALE_PRODUCT"
      row.critical = true
      row.notes.push([row.status, row.sku, "v" + row.skuVersion, row.reason].join(" · "))
      delete row.sku
      delete row.skuVersion
      row.version++
      doc.status = "NEEDS_REVIEW"
      doc.version++
    }
  }
}
const mapping: Handler = (w, actor, _, payload) => {
  const { id, supplier, value, decision } = z
    .object({ id: field, supplier: z.string(), value: token, decision: z.enum(["propose", "approve", "revoke"]) })
    .parse(payload)
  if (supplier) check(find(w.suppliers, supplier).active, "INACTIVE")
  const p = find(w.products, id)
  check(p.active, "INACTIVE")
  const aliases = (p.aliases ??= [])
  const match = aliases.find((a) => a.value === value && a.supplier === supplier && a.status !== "REVOKED")
  if (decision === "propose") {
    check(!match, "DUPLICATE_CODE")
    aliases.push({ value, supplier, proposer: actor.id, status: "PENDING", version: p.version })
  } else {
    check(match, "INACTIVE")
    if (decision === "approve") {
      check(match.status === "PENDING" && match.version === p.version, "STALE_PRODUCT")
      check(match.proposer !== actor.id, "SELF_APPROVAL")
      check(!w.products.some((q) => identified(q, supplier, value)), "DUPLICATE_CODE")
      match.status = "ACTIVE"
    } else {
      match.status = "REVOKED"
      invalidate(w, p)
    }
  }
  return { id }
}
const suppliers: Handler = (w, actor, action, payload) => {
  requireRole(actor, "Buyer", "Admin")
  const props = z.object({ name: field, email: z.email().max(254), city: field }).parse(payload)
  const id =
    action === "records.createSupplier" ? nextId("SUP", w.suppliers) : z.object({ id: field }).parse(payload).id
  check(!w.suppliers.some((s) => s.id !== id && normalize(s.name) === normalize(props.name)), "DUPLICATE_SUPPLIER")
  if (action === "records.createSupplier") w.suppliers.unshift({ ...props, id, version: 1, active: true })
  else {
    const supplier = find(w.suppliers, id)
    const { active } = z.object({ active: z.boolean() }).parse(payload)
    Object.assign(supplier, props, { active, version: supplier.version + 1 })
  }
  return { id, href: "/suppliers/" + id }
}
const offers: Handler = (w, actor, action, payload) => {
  requireRole(actor, "Buyer", "Admin")
  const props = z
    .object({
      sku: field,
      supplier: field,
      price: z.int().positive().max(1000000000),
      available: z.int().nonnegative().max(100000),
      moq: z.int().positive().max(100000),
      days: z.int().nonnegative().max(365),
      until: z.iso.date(),
    })
    .parse(payload)
  const p = find(w.products, props.sku)
  check(p.active && find(w.suppliers, props.supplier).active, "INACTIVE")
  check(props.until >= today(), "EXPIRED_OFFER")
  check(props.available === 0 || props.moq <= props.available, "INVALID_MOQ")
  if (action === "records.createOffer") {
    const id = nextId("OFF", w.offers)
    w.offers.unshift({ ...props, id, version: 1, skuVersion: p.version })
    return { id }
  }
  const { id } = z.object({ id: field }).parse(payload)
  const offer = find(w.offers, id)
  check(offer.sku === props.sku && offer.supplier === props.supplier, "STALE_PRODUCT")
  Object.assign(offer, props, { version: offer.version + 1, skuVersion: p.version })
  return { id }
}
export const manage: Handler = (w, actor, action, payload) => {
  if (["records.createSupplier", "records.updateSupplier"].includes(action))
    return suppliers(w, actor, action, payload)
  if (["records.createOffer", "records.updateOffer"].includes(action)) return offers(w, actor, action, payload)
  requireRole(actor, "Catalog", "Admin")
  if (action === "records.preview") return preview(w, payload)
  if (action === "records.commit") return commit(w, payload)
  if (action === "records.mapping") return mapping(w, actor, action, payload)
  if (action === "records.createProduct") {
    const data = schema.parse(payload)
    check(!collision(w.products, data), "DUPLICATE_CODE")
    w.products.unshift(initial(data))
    return { id: data.id, href: "/catalog/" + data.id }
  }
  if (action === "records.updateProduct" || action === "records.archiveProduct") {
    const p = find(w.products, z.object({ id: field }).parse(payload).id)
    const patch = action === "records.archiveProduct" ? { active: !p.active } : schema.parse(payload)
    if ("code" in patch)
      check(
        !collision(
          w.products.filter((q) => q.id !== p.id),
          patch,
        ),
        "DUPLICATE_CODE",
      )
    p.history.unshift(JSON.stringify({ ...p, history: undefined, aliases: undefined }))
    invalidate(w, p)
    for (const offer of w.offers.filter((o) => o.sku === p.id)) offer.skuVersion ??= p.version
    Object.assign(p, patch, { version: p.version + 1 })
    return { id: p.id }
  }
  throw new DomainError("NOT_FOUND", 404)
}
