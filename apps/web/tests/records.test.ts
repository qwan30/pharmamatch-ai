import { createElement } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { AppContext, type App } from "../lib/app"
import Records from "../features/records"
import { project } from "../server/operations"
import { allowed } from "../lib/navigation"
import { seed } from "../server/seed"
import { eligible } from "../features/purchasing/calculations"
import { zipSync, strToU8 } from "fflate"
import { expect, it } from "vitest"
import { handle, seedDocuments } from "../features/records/server"
import type { Actor, Product, Workspace } from "../lib/model"
import { csv, projectReviewDocuments, reviewRoute } from "../features/records/format"

const products: Product[] = ["Pana Example Extra", "Amox Example 500", "Para Example 650", "Vit Example C"].map(
  (name, i) => ({
    id: "SYN-PM-010" + (i + 1),
    code: "CODE-" + (i + 1),
    name,
    ingredient: "ING-" + i,
    strength: ["500/65 mg", "500 mg", "650 mg", "500 mg"][i],
    route: "Oral",
    release: "Immediate",
    form: "Tablet",
    manufacturer: "Mfr " + i,
    pack: "H100",
    units: 100,
    category: "Medicine",
    active: true,
    version: 1,
    history: [],
  }),
)
const supplier = { id: "SUP-1001", name: "A", city: "Hue", email: "a@example.org", active: true, version: 1 }
const reviewer: Actor = { id: "m1", name: "A", roles: ["Reviewer", "Buyer", "Catalog", "Finance", "Admin"] }
function setup() {
  const skus = structuredClone(products)
  const w: Workspace = {
    id: "T",
    name: "A",
    version: 1,
    policy: "",
    members: [],
    products: skus,
    suppliers: [{ ...supplier }],
    warehouses: [{ id: "WH", code: "W", name: "Main", active: true, location: "Hue", version: 1 }],
    offers: [],
    imports: [],
    requests: [],
    orders: [],
    receipts: [],
    movements: [],
    stock: [],
    invoices: [],
    lots: [],
    threads: [],
    audit: [],
    documents: seedDocuments(skus, [supplier]),
  }
  const run = (action: string, payload: unknown, actor = reviewer) => handle(w, actor, "records." + action, payload)
  const doc = w.documents[0]
  const review = (i: number, decision: string, extra = {}, actor = reviewer) =>
    run("review", { id: doc.id, row: doc.rows[i].id, version: doc.rows[i].version, decision, ...extra }, actor)
  const apply = () => run("apply", { id: doc.id, until: "2099-12-01", moq: 1, days: 2 })
  const upload = (content: string, name = "a.csv") =>
    run("upload", {
      name,
      kind: "SUPPLIER_QUOTE",
      supplier: supplier.id,
      data: Buffer.from(content).toString("base64"),
    })
  return { w, doc, run, review, apply, upload }
}
it("resolves the four-row quote with secondary evidence, creating only usable offers once", () => {
  const { doc, w, review, apply } = setup()
  expect(doc.rows.map((r) => r.status)).toEqual([
    "AUTO_MATCHED",
    "NEEDS_REVIEW",
    "REJECTED_CONFLICT",
    "NEEDS_REVIEW",
  ])
  expect(apply).toThrow()
  const original = doc.rows[1].original
  review(1, "claim")
  expect(() => review(1, "confirm", { sku: products[1].id })).toThrow("IDENTITY_GATE_FAILED")
  review(1, "correct", { sku: products[1].id, reason: "See second sheet" })
  expect(doc.rows[1].original).toBe(original)
  review(1, "confirm", { sku: products[1].id })
  review(2, "claim")
  expect(() => review(2, "confirm", { sku: products[2].id })).toThrow("IDENTITY_GATE_FAILED")
  expect(() => review(2, "correct", { sku: products[2].id, reason: "guess" })).toThrow()
  review(2, "exclude", { reason: "CONFLICT_UNRESOLVED" })
  review(3, "claim")
  review(3, "exclude", { reason: "UNKNOWN_IDENTITY" })
  expect(doc.status).toBe("READY")
  apply()
  expect(w.offers.map((o) => o.price).sort()).toEqual([120000, 95000])
  expect(doc.status).toBe("APPLIED")
  expect(apply).toThrow()
  expect(() => review(2, "reopen")).toThrow()
})
it("guards ownership, stale row versions, expired claims, and escalation", () => {
  const { doc, review, run } = setup()
  const other: Actor = { ...reviewer, id: "m2", roles: ["Buyer"] }
  review(1, "claim")
  expect(() => review(1, "claim", {}, other)).toThrow()
  expect(() => review(1, "correct", { version: 1, sku: products[1].id, reason: "Sheet 2" })).toThrow(
    "STALE_VERSION",
  )
  doc.rows[1].lease = 1
  expect(() => review(1, "exclude", { reason: "NON_PRODUCT" })).toThrow()
  review(1, "claim", {}, other)
  review(1, "escalate", { reason: "Needs review" }, other)
  expect(() => review(1, "claim", {}, other)).toThrow()
  expect(() => run("retry", { id: "DOC-1004" }, other)).toThrow()
  run("retry", { id: "DOC-1004" })
  expect(doc.rows[1].escalated).toBe(true)
})
it("routes purchase lists and invoices, blocking zero-usable rows", () => {
  const { w, review, run, apply, doc } = setup()
  for (const i of [0, 1, 2, 3]) {
    if (!i) review(i, "reopen", { reason: "Check" })
    review(i, "claim")
    review(i, "exclude", { reason: "DUPLICATE_ROW" })
  }
  expect(doc.status).toBe("READY")
  expect(apply).toThrow()
  run("apply", { id: "DOC-1002", warehouse: "WH" })
  expect(w.requests[0].lines).toEqual([{ sku: products[0].id, qty: 20 }])
  expect(() => run("apply", { id: "DOC-1003", warehouse: "WH" })).toThrow()
  expect(w.orders).toHaveLength(0)
  expect(w.invoices).toHaveLength(0)
})
it("parses verified identifiers, repeated headers, grouped prices, unknowns and hostile CSV safely", () => {
  const { upload, w } = setup()
  const src = "sku,quantity,price\nCODE-1,20,95.000\nsku,quantity,price\nCODE-2,,=1+2\nMISSING,3,0"
  const first = upload(src)
  expect(upload(src, "b.csv").id).toBe(first.id)
  const rows = w.documents.find((d) => d.id === first.id)!.rows
  expect(rows).toHaveLength(3)
  expect(rows[0]).toMatchObject({ status: "AUTO_MATCHED", price: 95000, quantity: 20, skuVersion: 1 })
  expect(rows[1]).toMatchObject({ price: null, quantity: null })
  expect(rows[2].sku).toBeUndefined()
  expect(() => upload(src, "wrong.exe")).toThrow()
  expect(() => upload("sku,quantity\na,1\u0000")).toThrow()
  expect(csv([[" =1+1", "@SUM", "normal", "a,b", 1]])).toContain(`"' =1+1","'@SUM","normal","a,b",1`)
})
it("requires a reviewer to transcribe only amounts present in the source text", () => {
  const { upload, run, w } = setup()
  const { id } = upload("sku,quantity,price\nCODE-1,20 packs,95 000 VND")
  const r = w.documents.find((d) => d.id === id)!.rows[0]
  const resolve = (decision: string, amounts = {}) =>
    run("review", { id, row: r.id, version: r.version, decision, ...amounts })
  expect(r.status).toBe("NEEDS_REVIEW")
  resolve("claim")
  const input = { quantity: "20", price: "95000", reason: "Checked units and currency against row 2" }
  expect(() => resolve("correct", { ...input, price: "90000" })).toThrow("EVIDENCE_REQUIRED")
  resolve("correct", input)
  expect(r).toMatchObject({ quantity: 20, price: 95000, status: "NEEDS_REVIEW" })
  expect(r.original).toContain("95 000 VND")
  resolve("confirm", { sku: products[0].id })
  expect(r.status).toBe("MANUAL_MATCHED")
})
it("reads inert single-sheet XLSX with formula cells routed to review and rejects external links", () => {
  const { run, w } = setup()
  const row = (r: number, body: string) => '<row r="' + r + '">' + body + "</row>"
  const sheet =
    "<worksheet><sheetData>" +
    row(
      1,
      ["sku", "quantity", "price"]
        .map((key, i) => '<c r="' + "ABC"[i] + '1" t="inlineStr"><is><t>' + key + "</t></is></c>")
        .join(""),
    ) +
    row(2, '<c r="A2" t="s"><v>0</v></c><c r="B2"><v>20</v></c><c r="C2"><f>4*5</f><v>20</v></c>') +
    "</sheetData></worksheet>"
  function upload(links: string) {
    const file = zipSync({
      "xl/worksheets/sheet1.xml": strToU8(sheet),
      "[Content_Types].xml": strToU8("<Types/>"),
      "xl/workbook.xml": strToU8("<workbook/>"),
      "xl/sharedStrings.xml": strToU8("<sst><si><t>CODE-1</t></si></sst>"),
      "_rels/.rels": strToU8(links),
    })
    return run("upload", {
      name: "quote.xlsx",
      kind: "SUPPLIER_QUOTE",
      supplier: supplier.id,
      data: Buffer.from(file).toString("base64"),
    })
  }
  const { id } = upload("<Relationships/>")
  const source = w.documents.find((d) => d.id === id)?.rows[0]
  expect(source).toMatchObject({ quantity: 20, price: null, status: "NEEDS_REVIEW" })
  expect(source?.original).toContain("=4*5")
  expect(() => upload('<Relationship TargetMode="External" />')).toThrow()
})
it("never fast-paths an identifier with conflicting strength or other observed identity", () => {
  for (const [name, value] of Object.entries({
    strength: "500 mg",
    manufacturer: "B",
    name: "Other",
    form: "Capsule",
    pack: "H10",
    release: "Extended",
    ingredient: "Z",
    route: "Other",
  })) {
    const { upload, w } = setup()
    const result = upload(`sku,quantity,price,${name}\nCODE-3,20,100,${value}`)
    expect(w.documents.find((d) => d.id === result.id)?.rows[0].status).toBe("REJECTED_CONFLICT")
  }
})
it("blocks duplicate identifiers, rechecks selected import rows, and preserves old SKU revisions", () => {
  const { w, run } = setup()
  const { version, active, history, ...product } = w.products[0]
  expect([version, active, history.length]).toEqual([1, true, 0])
  expect(() => run("createProduct", { ...product, id: "NEW" })).toThrow()
  const data = Buffer.from(
    "id,name,ingredient,strength,form,manufacturer,pack,units,code,category,route,release\nSKU-1,Example,A,50 mg,Tablet,Mfr,H10,10,C1,Med,Oral,Immediate\nSKU-2,,A,50 mg,Tablet,Mfr,H10,10,C2,Med,Oral,Immediate",
  ).toString("base64")
  const { id } = run("preview", { name: "items.csv", data })
  expect(w.imports[0].rows[1].error).toBeTruthy()
  expect(() => run("commit", { id, rows: [0, 1] })).toThrow()
  run("commit", { id, rows: [0] })
  expect(w.products.filter((p) => p.code === "C1")).toHaveLength(1)
  run("updateProduct", { ...product, route: "ORAL", release: "IMMEDIATE", name: "Revision" })
  expect(w.products.find((p) => p.id === product.id)?.version).toBe(2)
})
it("requires independent approval and invalidates old supplier mappings", () => {
  const { w, run } = setup()
  const id = products[0].id
  const params = { id, value: "ALT-CODE", supplier: supplier.id }
  run("mapping", { ...params, decision: "propose" })
  expect(() => run("mapping", { ...params, decision: "approve" })).toThrow()
  run("mapping", { ...params, decision: "approve" }, { ...reviewer, id: "other" })
  expect(w.products[0].aliases?.some((a) => a.value === params.value && a.status === "ACTIVE")).toBe(true)
})
it("blocks stale document application after a product revision and keeps applied evidence immutable", () => {
  const { w, run } = setup()
  const p = w.products[0]
  const doc = w.documents[1]
  run("apply", { id: doc.id, warehouse: "WH" })
  run("archiveProduct", { id: p.id })
  expect(doc.status).toBe("APPLIED")
  expect(doc.rows[0].skuVersion).toBe(1)
  expect(w.documents[0].rows[0].status).toBe("NEEDS_REVIEW")
  expect(w.documents[2].status).toBe("NEEDS_REVIEW")
  expect(() => run("apply", { id: "DOC-1003", number: "demo", order: "PO-1038" })).toThrow()
})
it("routes verified invoice rows to a linked draft only for Finance", () => {
  const { run, w } = setup()
  const { orders } = seed("north")
  w.orders = orders
  const data = { id: "DOC-1003", order: "PO-1038", number: "EX-77" }
  expect(() => run("apply", data, { ...reviewer, roles: ["Buyer"] })).toThrow("FORBIDDEN")
  run("apply", data)
  expect(w.invoices[0]).toMatchObject({
    status: "DRAFT",
    source: "DOC-1003",
    number: "EX-77",
    sku: "SYN-PM-0101",
    total: 1995000,
  })
  expect(w.documents[2].target).toEqual("/invoices/" + w.invoices[0].id)
  expect(w.orders).toHaveLength(orders.length)
})
it("enforces supplier and offer edits and prevents new offers from inactive suppliers", () => {
  const { run, w } = setup()
  const supplierId = run("createSupplier", { name: "New supplier", email: "new@example.org", city: "Hue" }).id!
  const o = {
    supplier: supplierId,
    sku: products[0].id,
    price: 95000,
    days: 1,
    moq: 2,
    available: 10,
    until: "2099-01-01",
  }
  expect(() => run("createOffer", o, { ...reviewer, roles: ["Auditor"] })).toThrow("FORBIDDEN")
  expect(() => run("createOffer", { ...o, until: "2000-01-01" })).toThrow("EXPIRED_OFFER")
  const id = run("createOffer", o).id
  const offer = w.offers[0]
  expect(eligible(w, offer, 1)).toBe(false)
  expect(eligible(w, offer, 10)).toBe(true)
  expect(eligible(w, offer, 11)).toBe(false)
  run("updateOffer", { ...o, id, price: 96000 })
  expect(offer.version).toBe(2)
  run("updateSupplier", {
    id: supplierId,
    name: "New supplier",
    email: "new@example.org",
    city: "Hue",
    active: false,
  })
  expect(eligible(w, offer, 10)).toBe(false)
  expect(() => run("createOffer", o)).toThrow("INACTIVE")
})
it("keeps unqualified roles out of review and blocks unknown product identity", () => {
  const { review, run } = setup()
  expect(() => review(2, "claim", {}, { ...reviewer, roles: ["Finance"] })).toThrow("FORBIDDEN")
  expect(() => run("createProduct", { ...products[1], id: "NEW", code: "NEW", manufacturer: "UNKNOWN" })).toThrow()
})
it("guards against mismatched SKU on invoice, even for the right supplier", () => {
  const { run, w } = setup()
  const { orders } = seed("north")
  w.orders = orders
  const order = orders.find((o) => o.id === "PO-1038")!
  order.lines[0].sku = "SYN-PM-0102"
  expect(() => run("apply", { id: "DOC-1003", order: order.id, number: "EX-01" })).toThrow("IDENTITY_GATE_FAILED")
  expect(w.invoices).toHaveLength(0)
})
it("requires a qualified reviewer or catalog manager on every conflict transition, including after reopening", () => {
  const { doc, review } = setup()
  const row = doc.rows[2]
  const buyer: Actor = { ...reviewer, roles: ["Buyer"] }
  const ordinary: Actor = { ...reviewer, roles: ["Reviewer"] }
  const qualified: Actor = { ...ordinary, qualified: true }
  const catalog: Actor = { ...reviewer, roles: ["Catalog"] }
  expect(row.status).toBe("REJECTED_CONFLICT")
  expect(() => review(2, "claim", {}, buyer)).toThrow("FORBIDDEN")
  expect(() => review(2, "claim", {}, ordinary)).toThrow("FORBIDDEN")
  review(2, "claim", {}, catalog)
  for (const decision of ["claim", "release", "correct", "exclude", "confirm", "escalate"]) {
    expect(() => review(2, decision, { reason: "UNKNOWN_IDENTITY", sku: products[2].id }, buyer)).toThrow(
      "FORBIDDEN",
    )
  }
  expect(() => review(2, "confirm", { sku: products[2].id }, catalog)).toThrow("IDENTITY_GATE_FAILED")
  review(2, "exclude", { reason: "CONFLICT_UNRESOLVED" }, qualified)
  expect(() => review(2, "reopen", { reason: "Try again" }, buyer)).toThrow("FORBIDDEN")
  review(2, "reopen", { reason: "More evidence" }, catalog)
  expect(() => review(2, "claim", {}, buyer)).toThrow("FORBIDDEN")
  expect(() => review(3, "claim", {}, catalog)).toThrow("FORBIDDEN")
  review(3, "claim", {}, buyer)
})
it("projects only critical evidence for Catalog and lets the role claim an escalated correction", () => {
  const { w, doc, review } = setup()
  const catalog: Actor = { ...reviewer, roles: ["Catalog"] }
  const buyer: Actor = { ...reviewer, roles: ["Buyer"] }
  const initial = projectReviewDocuments(w.documents)
  expect(initial).toHaveLength(1)
  expect(initial[0].hash).toBe("")
  expect(initial[0].rows.map((r) => r.id)).toEqual(["3"])
  review(1, "claim", {}, buyer)
  expect(() => review(1, "correct", { sku: products[1].id, reason: "Second sheet" }, buyer)).toThrow("FORBIDDEN")
  review(1, "escalate", { reason: "Verify secondary evidence" }, buyer)
  expect(projectReviewDocuments(w.documents)[0].rows.map((r) => r.id)).toEqual(["2", "3"])
  review(1, "claim", {}, catalog)
  review(1, "correct", { sku: products[1].id, reason: "Second sheet" }, catalog)
  review(1, "confirm", { sku: products[1].id }, catalog)
  expect(() => review(1, "reopen", { reason: "Check" }, buyer)).toThrow("FORBIDDEN")
  expect(doc.rows[1].status).toBe("MANUAL_MATCHED")
})
it("resolves a task link to exactly one document row and rejects unknown tasks", () => {
  const { w, doc } = setup()
  expect(reviewRoute(w.documents, "DOC-1001-3")).toEqual({ doc, row: doc.rows[2] })
  expect(reviewRoute(w.documents, "DOC-1001-99")).toBeUndefined()
  expect(reviewRoute(projectReviewDocuments(w.documents), "DOC-1001-1")).toBeUndefined()
})
it("blocks stale SKU revisions and invalid pack terms from ordinary review", () => {
  const { run, doc, review, w } = setup()
  run("archiveProduct", { id: w.products[0].id })
  expect(doc.rows[0].status).toBe("NEEDS_REVIEW")
  expect(() => review(0, "claim", {}, { ...reviewer, roles: ["Buyer"] })).toThrow("FORBIDDEN")
  expect(() =>
    run("createOffer", {
      supplier: w.suppliers[0].id,
      sku: w.products[1].id,
      price: 1,
      moq: 10,
      available: 2,
      days: 1,
      until: "2099-01-01",
    }),
  ).toThrow("INVALID_MOQ")
})
function renderTask(path: string, member: string) {
  const workspace = seed("north")
  const actor = workspace.members.find((m) => m.id === member)!
  const w = project(workspace, actor)
  const noop = () => {}
  const value: App = {
    actor,
    path,
    w,
    locale: "en",
    session: { actor, profiles: [], orgs: [], tenant: w.id, demo: true, csrf: "" },
    t: (en) => en,
    date: (iso) => iso,
    money: (v) => String(v),
    go: noop,
    act: async () => null,
    pending: false,
    can: (...roles) => roles.some((r) => actor.roles.includes(r)),
    notify: noop,
    setLocale: noop,
    switchTenant: async () => {},
    logout: async () => {},
    reload: noop,
  }
  return renderToStaticMarkup(createElement(AppContext.Provider, { value }, createElement(Records)))
}
it("renders the scoped role queue, exact task and read-only conflict path", () => {
  const catalog = seed("north").members.find((m) => m.id === "hai")!
  expect(allowed(catalog, "/review/DOC-1001-3")).toBe(true)
  expect(allowed(catalog, "/documents/DOC-1001/review")).toBe(true)
  expect(allowed(catalog, "/documents/DOC-1001")).toBe(false)
  const queue = renderTask("/review", "hai")
  expect(queue).toContain("/review/DOC-1001-3")
  expect(queue).not.toContain('href="/documents')
  expect(queue).not.toContain("/review/DOC-1001-2")
  const detail = renderTask("/review/DOC-1001-3", "hai")
  expect(detail).toContain("Claim task")
  expect(detail).toContain("Exclude row")
  expect(detail).toContain("Blocked by identity checks")
  expect(detail).not.toContain('href="/documents')
  expect(renderTask("/review/DOC-1001-2", "hai")).toContain("Record not found")
  expect(renderTask("/review/DOC-1001-3", "minh")).not.toContain("Exclude row")
  expect(renderTask("/review/DOC-1001-3", "hoa")).toContain("Exclude row")
})
it("never accepts transcribed values from formulas, ambiguous units or mismatched sources", () => {
  for (const source of [
    "20 packs,=95000",
    "20 or 22 packs,95 000 VND",
    "20 boxes,95.000 USD",
    "20 packs,95000 + 5000 VND",
  ]) {
    const { w, upload, run } = setup()
    const { id } = upload("sku,quantity,price\nCODE-1," + source)
    const row = w.documents.find((d) => d.id === id)!.rows[0]
    const action = (decision: string, extra = {}) =>
      run("review", { id, row: row.id, version: row.version, decision, ...extra })
    action("claim")
    expect(() => action("correct", { quantity: "20", price: "95000", reason: "Looked at source" })).toThrow(
      "EVIDENCE_REQUIRED",
    )
    expect(row.corrected).toBeFalsy()
  }
})
it("preserves authorized report metadata alongside critical tasks without disclosing unrelated evidence", () => {
  const { w, doc } = setup()
  const report = w.documents.map((d) => ({
    ...d,
    hash: "",
    rows: d.rows.map((r) => ({
      ...r,
      original: "",
      raw: "",
      reason: "",
      observed: undefined,
      evidence: undefined,
      notes: [],
    })),
  }))
  const projected = projectReviewDocuments(w.documents, report)
  expect(projected).toHaveLength(w.documents.length)
  expect(projected[0].rows).toHaveLength(doc.rows.length)
  expect(projected[0].rows[2].original).toEqual(doc.rows[2].original)
  expect(projected[0].rows[1].original).toBe("")
  expect(projectReviewDocuments(projected)[0].rows.map((r) => r.id)).toEqual(["3"])
  const jobs = projectReviewDocuments(
    w.documents,
    report.map((d) => ({ ...d, rows: [] })),
  )
  expect(jobs).toHaveLength(w.documents.length)
  expect(jobs[0].rows.map((r) => r.id)).toEqual(["3"])
  expect(jobs[3].rows).toHaveLength(0)
})
it("only a verified identity correction can move a blocked row back into confirmation", () => {
  const { doc, review } = setup()
  const row = doc.rows[2]
  const product = products[2]
  row.evidence = { source: "Verified correction sheet", sku: product.id, strength: product.strength }
  review(2, "claim")
  review(2, "correct", { sku: product.id, reason: "Transcribed strength from verified correction sheet" })
  expect(row.status).toBe("NEEDS_REVIEW")
  expect(row.critical).toBe(true)
  expect(() => review(2, "confirm", { sku: product.id }, { ...reviewer, roles: ["Buyer"] })).toThrow("FORBIDDEN")
  review(2, "confirm", { sku: product.id })
  expect(row.status).toBe("MANUAL_MATCHED")
})
