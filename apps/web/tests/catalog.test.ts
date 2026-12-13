import { createElement } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { expect, it, vi } from "vitest"
import { AppContext, type App } from "@/lib/app"
import { seed } from "@/server/seed"
import { tenantQueryKey } from "@/lib/query/keys"
import type { SKU, ImportRow } from "@/lib/core.generated"
import Catalog from "@/components/catalog"
import { selectedForCommit } from "@/components/catalog/imports"

const location = vi.hoisted(() => new URLSearchParams())
vi.mock("next/navigation", () => ({ useSearchParams: () => location }))

const sku: SKU = {
  id: "01900000-0000-7000-8000-000000000101",
  version: 3,
  revision: 2,
  revisionId: "r2",
  identitySignature: "sample",
  quality: [],
  skuCode: "SYN-TEST",
  brand: "Test product",
  dosageForm: "TABLET",
  route: "ORAL",
  releaseType: "IMMEDIATE",
  manufacturerCode: "SYN-MFR",
  provenance: "manual",
  status: "ACTIVE",
  components: ["500", "65"].map((amount, index) => ({
    ingredientCode: "ING-" + index,
    amount,
    unit: "mg",
    denominatorAmount: "1",
    denominatorUnit: "tablet",
  })),
  pack: {
    baseUnit: "TABLET",
    orderUnit: "BOX",
    baseUnitsPerOrderPack: 100,
    levels: [{ unit: "BOX", child: "TABLET", count: 100 }],
  },
  identifiers: [],
}
function render(path: string, permissions: string[]) {
  const client = new QueryClient()
  const tenant = "north"
  const key = (url: string) => tenantQueryKey(tenant, "master", url)
  client.setQueryData(key("catalog/skus?limit=25"), { data: [sku], meta: { version: 1 } })
  client.setQueryData(key("catalog/skus/" + sku.id), { data: sku, meta: { version: sku.version } })
  client.setQueryData(key("catalog/skus/" + sku.id + "/revisions/1"), {
    data: { ...sku, revision: 1, brand: "Previous name" },
    meta: { version: 1 },
  })
  const w = seed(tenant)
  const actor = w.members[0]!
  const directory = (url: string) => tenantQueryKey(tenant, "master", "directory", url)
  client.setQueryData(directory("catalog/skus/" + sku.id + "/revisions"), [sku])
  client.setQueryData(directory("catalog/skus"), [sku])
  client.setQueryData(directory("suppliers"), [{ id: "sup", name: "Synthetic supplier", status: "ACTIVE" }])
  client.setQueryData(key("catalog/aliases?skuId=" + sku.id + "&limit=25"), {
    meta: { version: 1 },
    data: [{ id: "proposed", rawAlias: "Initial spelling", status: "PROPOSED", proposedBy: actor.id }],
  })
  client.setQueryData(key("offers?limit=25"), {
    meta: { version: 1 },
    data: [
      {
        id: "offer",
        supplierId: "sup",
        skuId: sku.id,
        skuRevisionId: sku.revisionId,
        revision: 2,
        orderUnit: "BOX",
        baseUnitsPerOrderPack: 100,
        priceVnd: "9007199254740993",
        taxBps: 100,
        moq: 1,
        availablePacks: null,
        validFrom: "2027-01-01",
        validTo: "2027-12-31",
        leadDays: 2,
        status: "ACTIVE",
      },
    ],
  })
  const noop = () => {}
  const app: App = {
    path,
    locale: "en",
    w: { ...w, permissions },
    session: { tenant, actor, csrf: "", orgs: [], profiles: [], demo: false },
    actor,
    t: (en) => en,
    date: (iso) => iso,
    money: String,
    can: () => false,
    pending: false,
    act: async () => null,
    go: noop,
    notify: noop,
    setLocale: noop,
    logout: async () => {},
    switchTenant: async () => {},
    reload: noop,
  }
  return renderToStaticMarkup(
    createElement(
      QueryClientProvider,
      { client },
      createElement(AppContext.Provider, { value: app }, createElement(Catalog)),
    ),
  )
}
it("renders complete identity and keeps authoring controls out of the read-only catalog", () => {
  const html = render("/catalog", ["catalog.read"])
  for (const text of [
    "SYN-TEST",
    "Test product",
    "500 mg",
    "65 mg",
    "TABLET",
    "BOX",
    "100",
    "ORAL",
    "IMMEDIATE",
    "SYN-MFR",
  ])
    expect(html).toContain(text)
  expect(html).not.toContain("New SKU")
  expect(html).not.toContain("Import file")
  expect(render("/catalog", ["catalog.read", "catalog.write"])).toContain("New SKU")
  expect(render("/catalog/new", ["catalog.read"])).toContain("Access restricted")
})
it("excludes invalid and unselected rows and reconstructs the original selection on retry", () => {
  const rows: ImportRow[] = ["VALID", "INVALID", "WARNING", "VALID"].map((status, i) => ({
    rowNumber: i + 2,
    status,
    code: "SKU-" + i,
    issues: [],
    outcome: "PENDING",
  }))
  expect(selectedForCommit(rows, [2, 3, 4], false)).toEqual([2, 4])
  rows[0]!.outcome = "COMMITTED"
  rows[3]!.outcome = "EXCLUDED"
  expect(selectedForCommit(rows, [], true)).toEqual([2, 4])
})

it("keeps the current author's alias pending and makes historical SKU details read-only", () => {
  const path = "/catalog/" + sku.id
  const grants = ["catalog.read", "catalog.write", "alias.approve"]
  const current = render(path, grants)
  expect(current).toContain("Requires another reviewer")
  expect(current).not.toContain("Approve alias")
  expect(current).toContain("Edit SKU")
  location.set("revision", "1")
  try {
    const old = render(path, grants)
    expect(old).toContain("Previous name")
    expect(old).not.toContain("Edit SKU")
    expect(old).not.toContain("Archive SKU")
  } finally {
    location.delete("revision")
  }
})
it("shows exact VND beyond the safe integer range and distinguishes unknown stock", () => {
  const html = render("/offers", ["catalog.read"])
  expect(html).toContain("9,007,199,254,740,993 ₫")
  expect(html).toContain("1 / Unknown")
  expect(html).not.toContain("New offer")
  expect(html).not.toContain("Compare offers")
  expect(render("/offers", ["catalog.read", "offer.write"])).toContain("Compare offers")
})
