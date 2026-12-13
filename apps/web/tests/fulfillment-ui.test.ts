import { createHash, generateKeyPairSync, randomUUID, sign } from "node:crypto"
import { createServer } from "node:http"
import { createElement } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { NextRequest } from "next/server"
import { afterAll, beforeAll, expect, it, vi } from "vitest"
import { GET as login } from "@/app/api/auth/login/route"
import { GET as callback } from "@/app/api/auth/callback/route"
import { serviceAction, serviceView } from "@/server/identity"
import { GET as masterGet, POST as masterPost } from "@/app/api/master/[...path]/route"
import { servicePage } from "@/components/nav"
import Fulfillment from "@/components/fulfillment"
import { AppContext, type App } from "@/lib/app"
import { formatVnd } from "@/lib/design/money"
import { tenantQueryKey } from "@/lib/query/keys"
import type {
  GoodsReceipt,
  GoodsReceiptDetail,
  InventoryLot,
  InventoryStockBalance,
  SupplierInvoice,
  SupplierInvoiceDetail,
} from "@/lib/core.generated"
import { seed } from "@/server/seed"

vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams() }))

const { privateKey, publicKey } = generateKeyPairSync("rsa", { modulusLength: 2048 })
const org = randomUUID()
const person = randomUUID()
const whId = randomUUID()
const supId = randomUUID()
const skuId = randomUUID()
const skuRevId = randomUUID()
const poId = randomUUID()
const poLineId = randomUUID()
const receiptId = randomUUID()
const lotId = randomUUID()
const adjId = randomUUID()
const retId = randomUUID()
const invId = randomUUID()
const issueId = randomUUID()
const client = "workspace"

let base = ""
let nonce = ""
let challenge = ""
let access = ""
let refresh = ""

function idToken() {
  const seg = (data: unknown) => Buffer.from(JSON.stringify(data)).toString("base64url")
  const iat = Math.floor(Date.now() / 1000)
  const signed =
    seg({ alg: "RS256", kid: "primary" }) +
    "." +
    seg({ iss: base, sub: person, aud: client, exp: iat + 240, iat, nonce })
  return signed + "." + sign("RSA-SHA256", Buffer.from(signed), privateKey).toString("base64url")
}

const sampleReceipt: GoodsReceipt = {
  id: receiptId,
  receiptNo: "GR-2026-0001",
  version: 1,
  purchaseOrderId: poId,
  poNo: "PO-2026-0001",
  supplierId: supId,
  warehouseId: whId,
  warehouseName: "Hanoi Main",
  status: "DRAFT",
  deliveryNoteRef: "DN-001",
  notes: null,
  totalReceivedPacks: 12,
  acceptedBaseUnits: 1200,
  quarantinedBaseUnits: 0,
  rejectedBaseUnits: 0,
  createdBy: person,
  postedBy: null,
  postedAt: null,
  createdAt: "2026-12-13T11:00:00Z",
  updatedAt: "2026-12-13T11:00:00Z",
}

const sampleReceiptDetail: GoodsReceiptDetail = {
  receipt: sampleReceipt,
  lines: [
    {
      id: randomUUID(),
      receiptId,
      poLineId,
      lineNo: 1,
      skuId,
      skuRevisionId: skuRevId,
      skuCode: "SYN-PM-0101",
      skuName: "Hapacol 500",
      orderUnit: "BOX",
      baseUnitsPerOrderPack: 100,
      receivedPacks: 12,
      baseUnits: 1200,
      lotId,
      lotNumber: "LOT-26-A",
      expiryDate: "2028-06-30",
      disposition: "ACCEPTED",
      inspectionNote: null,
    },
  ],
  poStatus: "DISPATCHED",
}

const sampleStock: InventoryStockBalance = {
  warehouseId: whId,
  warehouseName: "Hanoi Main",
  skuId,
  skuCode: "SYN-PM-0101",
  skuName: "Hapacol 500",
  baseUnit: "TABLET",
  physicalBaseUnits: 2000,
  availableBaseUnits: 1200,
  quarantinedBaseUnits: 800,
  expiredBaseUnits: 0,
  damagedBaseUnits: 0,
  lotCount: 2,
  earliestExpiryDate: "2028-06-30",
}

const sampleLot: InventoryLot = {
  id: lotId,
  version: 2,
  warehouseId: whId,
  warehouseName: "Hanoi Main",
  skuId,
  skuCode: "SYN-PM-0101",
  skuName: "Hapacol 500",
  lotNumber: "LOT-26-A",
  expiryDate: "2028-06-30",
  disposition: "QUARANTINE",
  physicalBaseUnits: 800,
  availableBaseUnits: 0,
  isExpired: false,
  sourceReceiptId: receiptId,
  createdAt: "2026-12-13T11:05:00Z",
  updatedAt: "2026-12-13T11:05:00Z",
}

const sampleInvoice: SupplierInvoice = {
  id: invId,
  version: 2,
  invoiceNo: "INV-2026-0099",
  normalizedInvoiceNo: "inv-2026-0099",
  supplierId: supId,
  supplierName: "Synthetic North Pharma",
  purchaseOrderId: poId,
  sourceDocumentId: null,
  invoiceDate: "2026-12-13",
  status: "EXCEPTION",
  currency: "VND",
  subtotalVnd: "1440000",
  discountVnd: "0",
  netTotalVnd: "1440000",
  taxVnd: "72000",
  shippingVnd: "0",
  totalVnd: "1512000",
  blockingIssueCount: 1,
  paymentInitiated: false,
  createdBy: person,
  acceptedBy: null,
  acceptedAt: null,
  notes: null,
  createdAt: "2026-12-13T11:10:00Z",
  updatedAt: "2026-12-13T11:12:00Z",
}

const sampleInvoiceDetail: SupplierInvoiceDetail = {
  invoice: sampleInvoice,
  lines: [
    {
      id: randomUUID(),
      invoiceId: invId,
      lineNo: 1,
      skuId,
      skuCode: "SYN-PM-0101",
      skuName: "Hapacol 500",
      poLineId,
      billedPacks: 12,
      unitPriceVnd: "120000",
      taxBps: 500,
      discountVnd: "0",
      lineSubtotalVnd: "1440000",
      lineNetVnd: "1440000",
      lineTaxVnd: "72000",
      lineTotalVnd: "1512000",
      notes: null,
    },
  ],
  allocations: [],
  issues: [
    {
      id: issueId,
      invoiceId: invId,
      invoiceLineId: null,
      issueCode: "PRICE_VARIANCE",
      severity: "BLOCKING",
      waivable: false,
      status: "OPEN",
      expectedValue: "100000",
      actualValue: "120000",
      detail: "Billed unit price exceeds PO snapshot",
      resolvedBy: null,
      resolutionReason: null,
      resolvedAt: null,
    },
  ],
}

const server = createServer(async (req, res) => {
  const chunks: Buffer[] = []
  for await (const chunk of req) chunks.push(chunk)
  const raw = Buffer.concat(chunks)
  const url = new URL(req.url!, base)
  const sendJson = (value: unknown, status = 200) => {
    res.writeHead(status, { "content-type": "application/json" })
    res.end(JSON.stringify(value))
  }
  switch (url.pathname) {
    case "/.well-known/openid-configuration":
      return sendJson({
        issuer: base,
        authorization_endpoint: base + "/authorize",
        token_endpoint: base + "/token",
        jwks_uri: base + "/keys",
        response_types_supported: ["code"],
        subject_types_supported: ["public"],
        id_token_signing_alg_values_supported: ["RS256"],
        code_challenge_methods_supported: ["S256"],
      })
    case "/authorize": {
      nonce = url.searchParams.get("nonce")!
      challenge = url.searchParams.get("code_challenge")!
      const target = new URL(url.searchParams.get("redirect_uri")!)
      target.searchParams.set("code", "ok")
      target.searchParams.set("state", url.searchParams.get("state")!)
      res.writeHead(302, { location: target.toString() })
      return res.end()
    }
    case "/keys":
      return sendJson({
        keys: [{ ...publicKey.export({ format: "jwk" }), kid: "primary", alg: "RS256", use: "sig" }],
      })
    case "/token": {
      const form = new URLSearchParams(raw.toString())
      if (form.get("grant_type") === "refresh_token") {
        access = randomUUID()
        return sendJson({ access_token: access, token_type: "Bearer", expires_in: 180 })
      }
      const verifier = form.get("code_verifier") ?? ""
      if (createHash("sha256").update(verifier).digest("base64url") !== challenge) return sendJson({}, 400)
      access = randomUUID()
      refresh = randomUUID()
      return sendJson({
        access_token: access,
        refresh_token: refresh,
        id_token: idToken(),
        token_type: "Bearer",
        expires_in: 180,
      })
    }
  }
  if (req.headers.authorization !== "Bearer " + access) return sendJson({ code: "SESSION" }, 401)
  if (url.pathname === "/api/v1/me") {
    return sendJson({
      data: {
        actor: { id: person, name: "Linh" },
        memberships: [
          {
            id: org,
            name: "North pharmacy",
            active: true,
            roles: ["Admin", "Warehouse", "Finance"],
            permissions: ["catalog.read", "org.manage"],
          },
        ],
      },
    })
  }
  if (url.pathname === "/api/v1/organizations/" + org + "/select") return sendJson({ data: { id: org } })
  if (req.headers["x-organization-id"] !== org) return sendJson({ code: "FORBIDDEN" }, 403)
  if (url.pathname === "/api/v1/warehouses") return sendJson({ data: [], meta: { request_id: "w1", version: 1 } })
  if (url.pathname === "/api/v1/goods-receipts/" + receiptId + "/post" && req.method === "POST") {
    return sendJson({ data: { ...sampleReceiptDetail, receipt: { ...sampleReceipt, status: "POSTED", version: 2 } }, meta: { request_id: "gr1", version: 2 } })
  }
  if (url.pathname === "/api/v1/inventory/lots" && req.method === "GET") {
    return sendJson({ data: [sampleLot], meta: { request_id: "l1", version: 1, has_more: false } })
  }
  if (url.pathname === "/api/v1/inventory/lots/" + lotId + "/disposition" && req.method === "POST") {
    return sendJson({ data: { ...sampleLot, disposition: "AVAILABLE", version: 3 }, meta: { request_id: "l2", version: 3 } })
  }
  if (url.pathname === "/api/v1/inventory/adjustments/" + adjId + "/approve" && req.method === "POST") {
    return sendJson({ data: { id: adjId, status: "APPROVED" }, meta: { request_id: "a1", version: 2 } })
  }
  if (url.pathname === "/api/v1/inventory/returns/" + retId + "/approve" && req.method === "POST") {
    return sendJson({ data: { id: retId, status: "APPROVED" }, meta: { request_id: "r1", version: 2 } })
  }
  if (url.pathname === "/api/v1/invoices/" + invId + "/issues/" + issueId + "/resolve" && req.method === "POST") {
    return sendJson({ data: sampleInvoiceDetail, meta: { request_id: "i1", version: 3 } })
  }
  if (url.pathname === "/api/v1/purchase-orders/" + poId + "/close" && req.method === "POST") {
    return sendJson({ data: { purchaseOrder: { id: poId, status: "CLOSED" }, receivedPacks: 20, acceptedInvoiceCount: 1, blockingReasons: [] }, meta: { request_id: "c1", version: 5 } })
  }
  return sendJson({ code: "NOT_FOUND" }, 404)
})

beforeAll(async () => {
  await new Promise<void>((ok) => server.listen(0, "127.0.0.1", ok))
  const addr = server.address()
  if (!addr || typeof addr === "string") throw new Error("missing server address")
  base = "http://127.0.0.1:" + addr.port
  for (const [k, v] of Object.entries({
    PHARMAMATCH_AUTH: "oidc",
    PHARMAMATCH_ORIGIN: base,
    PHARMAMATCH_CORE_ORIGIN: base,
    PHARMAMATCH_OIDC_ISSUER: base,
    PHARMAMATCH_OIDC_CLIENT_ID: client,
    PHARMAMATCH_OIDC_CLIENT_SECRET: "",
    PHARMAMATCH_DEMO: "0",
  })) {
    vi.stubEnv(k, v)
  }
})

afterAll(() => {
  server.close()
  vi.unstubAllEnvs()
})

const cookieFrom = (r: Response) =>
  r.headers
    .getSetCookie()
    .map((c) => c.split(";")[0])
    .filter((c) => !c.endsWith("="))
    .join("; ")

async function signIn() {
  const host = new URL(base).host
  const start = await login(new NextRequest(base + "/api/auth/login", { headers: { host } }))
  const redirect = await fetch(start.headers.get("location")!, { redirect: "manual" })
  const end = await callback(
    new NextRequest(redirect.headers.get("location")!, { headers: { host, cookie: cookieFrom(start) } }),
  )
  const initialCookie = cookieFrom(end)
  const { session } = await (
    await serviceView(new NextRequest(base + "/api/workspace", { headers: { host, cookie: initialCookie } }))
  ).json()
  const selected = await serviceAction(
    new NextRequest(base + "/api/workspace", {
      headers: {
        host,
        cookie: initialCookie,
        origin: base,
        "x-tenant": "",
        "x-csrf-token": session.csrf,
        "idempotency-key": randomUUID(),
      },
    }),
    { action: "select", payload: { id: org } },
  )
  const cookie = cookieFrom(selected)
  const view = await (
    await serviceView(new NextRequest(base + "/api/workspace", { headers: { host, cookie } }))
  ).json()
  return { cookie, csrf: view.session.csrf as string, host }
}

it("proxies WP08 receiving, inventory, invoices, and PO close routes through /api/master", async () => {
  const { cookie, csrf, host } = await signIn()
  const headers = {
    host,
    cookie,
    origin: base,
    "x-tenant": org,
    "x-csrf-token": csrf,
    "content-type": "application/json",
    "idempotency-key": randomUUID(),
  }

  expect(
    (
      await masterPost(
        new NextRequest(base + "/api/master/goods-receipts/" + receiptId + "/post", {
          method: "POST",
          headers,
          body: JSON.stringify({ reason: "Post" }),
        }),
      )
    ).status,
  ).toBe(428)

  expect(
    (
      await masterPost(
        new NextRequest(base + "/api/master/goods-receipts/" + receiptId + "/post", {
          method: "POST",
          headers: { ...headers, "if-match": '"1"', "idempotency-key": randomUUID() },
          body: JSON.stringify({ reason: "Post" }),
        }),
      )
    ).status,
  ).toBe(200)

  expect(
    (
      await masterGet(
        new NextRequest(base + "/api/master/inventory/lots?disposition=QUARANTINE&nearExpiryDays=30", {
          headers: { host, cookie, "x-tenant": org },
        }),
      )
    ).status,
  ).toBe(200)

  expect(
    (
      await masterPost(
        new NextRequest(base + "/api/master/inventory/lots/" + lotId + "/disposition", {
          method: "POST",
          headers: { ...headers, "if-match": '"2"', "idempotency-key": randomUUID() },
          body: JSON.stringify({ disposition: "AVAILABLE", reason: "QA passed" }),
        }),
      )
    ).status,
  ).toBe(200)

  expect(
    (
      await masterPost(
        new NextRequest(base + "/api/master/inventory/adjustments/" + adjId + "/approve", {
          method: "POST",
          headers: { ...headers, "if-match": '"1"', "idempotency-key": randomUUID() },
          body: JSON.stringify({ reason: "Verified count" }),
        }),
      )
    ).status,
  ).toBe(200)

  expect(
    (
      await masterPost(
        new NextRequest(base + "/api/master/inventory/returns/" + retId + "/approve", {
          method: "POST",
          headers: { ...headers, "if-match": '"1"', "idempotency-key": randomUUID() },
          body: JSON.stringify({ reason: "Damaged carton" }),
        }),
      )
    ).status,
  ).toBe(200)

  expect(
    (
      await masterPost(
        new NextRequest(base + "/api/master/invoices/" + invId + "/issues/" + issueId + "/resolve", {
          method: "POST",
          headers: { ...headers, "if-match": '"2"', "idempotency-key": randomUUID() },
          body: JSON.stringify({ action: "REJECT_INVOICE", reason: "Checked" }),
        }),
      )
    ).status,
  ).toBe(200)

  expect(
    (
      await masterPost(
        new NextRequest(base + "/api/master/purchase-orders/" + poId + "/close", {
          method: "POST",
          headers: { ...headers, "if-match": '"4"', "idempotency-key": randomUUID() },
          body: JSON.stringify({ reason: "All received and invoiced" }),
        }),
      )
    ).status,
  ).toBe(200)
})

it("renders connected Receiving, Inventory, and 3-Way Invoices screens with non-waivable blocker & no-payment notice", () => {
  expect(servicePage("receipts", [], ["Warehouse"])).toBe(true)
  expect(servicePage("inventory", [], ["Warehouse"])).toBe(true)
  expect(servicePage("invoices", [], ["Finance"])).toBe(true)
  expect(servicePage("invoices", [], ["Warehouse"])).toBe(false)

  const queryClient = new QueryClient()
  const tenantId = org
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "goods-receipts?limit=25"), {
    data: [sampleReceipt],
    meta: { request_id: "g1", version: 1 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "goods-receipts/" + receiptId), {
    data: sampleReceiptDetail,
    meta: { request_id: "g2", version: 1 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "inventory/stock?limit=25"), {
    data: [sampleStock],
    meta: { request_id: "s1", version: 1 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "invoices?limit=25"), {
    data: [sampleInvoice],
    meta: { request_id: "i1", version: 2 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "invoices/" + invId), {
    data: sampleInvoiceDetail,
    meta: { request_id: "i2", version: 2 },
  })

  function renderView(path: string, roles: App["actor"]["roles"]) {
    const w = seed(tenantId)
    const actor = { ...w.members[0]!, id: person, name: "Linh", roles }
    const app: App = {
      path,
      locale: "en",
      w: { ...w, permissions: ["catalog.read"] },
      session: { tenant: tenantId, actor, csrf: "csrf", orgs: [], profiles: [], demo: false },
      actor,
      t: (en) => en,
      date: (iso) => iso,
      money: (val) => formatVnd(val, "en"),
      can: () => false,
      pending: false,
      act: async () => null,
      go: () => {},
      notify: () => {},
      setLocale: () => {},
      logout: async () => {},
      switchTenant: async () => {},
      reload: () => {},
    }
    return renderToStaticMarkup(
      createElement(
        QueryClientProvider,
        { client: queryClient },
        createElement(AppContext.Provider, { value: app }, createElement(Fulfillment)),
      ),
    )
  }

  const rcvHtml = renderView("/receiving/" + receiptId, ["Warehouse"])
  expect(rcvHtml).toContain("GR-2026-0001")
  expect(rcvHtml).toContain("LOT-26-A")
  expect(rcvHtml).toContain("Post receipt")

  const invStockHtml = renderView("/inventory", ["Warehouse"])
  expect(invStockHtml).toContain("SYN-PM-0101")
  expect(invStockHtml).toContain("1,200")
  expect(invStockHtml).toContain("800")

  const invoiceHtml = renderView("/invoices/" + invId, ["Finance"])
  expect(invoiceHtml).toContain("INV-2026-0099")
  expect(invoiceHtml).toContain("1,512,000 ₫")
  expect(invoiceHtml).toContain("Payment initiation: disabled")
  expect(invoiceHtml).toContain("PRICE_VARIANCE")
  expect(invoiceHtml).toContain("Non-waivable")
})
