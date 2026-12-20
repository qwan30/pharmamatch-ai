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
import { GET as masterGet, PATCH as masterPatch, POST as masterPost } from "@/app/api/master/[...path]/route"
import { servicePage } from "@/components/nav"
import Procurement from "@/components/procurement"
import { AppContext, type App } from "@/lib/app"
import { formatVnd } from "@/lib/design/money"
import { tenantQueryKey } from "@/lib/query/keys"
import type {
  ApprovalQueueItem,
  PurchaseOrder,
  PurchaseOrderDetail,
  PurchaseOrderRevision,
  PurchaseRequest,
  PurchaseRequestDetail,
} from "@/lib/core.generated"
import { seed } from "@/server/seed"

vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams() }))

const { privateKey, publicKey } = generateKeyPairSync("rsa", { modulusLength: 2048 })
const org = randomUUID()
const person = randomUUID()
const otherApprover = randomUUID()
const whId = randomUUID()
const supId = randomUUID()
const skuId = randomUUID()
const skuRevId = randomUUID()
const reqId = randomUUID()
const reqLineId = randomUUID()
const poId = randomUUID()
const poRevId = randomUUID()
const stepId = randomUUID()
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

const sampleRequest: PurchaseRequest = {
  id: reqId,
  requestNo: "PR-2026-0001",
  version: 2,
  warehouseId: whId,
  warehouseName: "Hanoi Main",
  title: "Monthly Paracetamol Restock",
  status: "OPEN",
  needByDate: "2026-12-20",
  sourceDocumentId: null,
  notes: null,
  lineCount: 1,
  totalRequestedPacks: 200,
  totalAllocatedPacks: 80,
  createdBy: person,
  createdAt: "2026-12-13T10:00:00Z",
  updatedAt: "2026-12-13T10:05:00Z",
}

const sampleRequestDetail: PurchaseRequestDetail = {
  purchaseRequest: sampleRequest,
  lines: [
    {
      id: reqLineId,
      requestId: reqId,
      lineNo: 1,
      skuId,
      skuRevisionId: skuRevId,
      skuCode: "SYN-PM-0101",
      skuName: "Hapacol 500",
      orderUnit: "BOX",
      baseUnitsPerOrderPack: 100,
      requestedPacks: 200,
      allocatedPacks: 80,
      remainingPacks: 120,
      needByDate: "2026-12-20",
      sourceDocumentId: null,
      sourceRowId: null,
      notes: null,
    },
  ],
  sourcingPlans: [],
  purchaseOrders: [],
}

const samplePo: PurchaseOrder = {
  id: poId,
  poNo: "PO-2026-0001",
  version: 3,
  revisionNo: 1,
  currentRevisionId: poRevId,
  snapshotHash: "a".repeat(64),
  supplierId: supId,
  supplierCode: "SUP-NORTH",
  supplierName: "Synthetic North Pharma",
  warehouseId: whId,
  warehouseName: "Hanoi Main",
  sourceRequestId: reqId,
  status: "DISPATCHED",
  currency: "VND",
  subtotalVnd: "24000000",
  discountVnd: "0",
  netTotalVnd: "24000000",
  taxVnd: "1200000",
  shippingVnd: "0",
  totalVnd: "25200000",
  requiredApprovals: 2,
  completedApprovals: 2,
  externalRef: "SIM-PO-2026-0001",
  simulationBanner: "SIMULATION - no real supplier contacted",
  createdBy: person,
  lastEditedBy: person,
  submittedBy: person,
  submittedAt: "2026-12-13T10:10:00Z",
  approvedAt: "2026-12-13T10:20:00Z",
  dispatchedAt: "2026-12-13T10:25:00Z",
  notes: null,
  createdAt: "2026-12-13T10:08:00Z",
  updatedAt: "2026-12-13T10:25:00Z",
}

const samplePoRevision: PurchaseOrderRevision = {
  id: poRevId,
  purchaseOrderId: poId,
  revisionNo: 1,
  snapshotHash: "a".repeat(64),
  formulaVersion: "vnd-v1",
  currency: "VND",
  subtotalVnd: "24000000",
  discountVnd: "0",
  netTotalVnd: "24000000",
  taxVnd: "1200000",
  shippingVnd: "0",
  totalVnd: "25200000",
  requiredApprovals: 2,
  approvalPolicyId: null,
  createdBy: person,
  createdAt: "2026-12-13T10:10:00Z",
}

const samplePoDetail: PurchaseOrderDetail = {
  purchaseOrder: samplePo,
  currentRevision: samplePoRevision,
  lines: [
    {
      id: randomUUID(),
      purchaseOrderId: poId,
      revisionId: poRevId,
      lineNo: 1,
      skuId,
      skuRevisionId: skuRevId,
      skuCode: "SYN-PM-0101",
      skuName: "Hapacol 500",
      offerId: null,
      offerRevisionId: null,
      sourceRequestLineId: reqLineId,
      orderUnit: "BOX",
      baseUnitsPerOrderPack: 100,
      qtyPacks: 200,
      baseUnits: 20000,
      unitPriceVnd: "120000",
      taxBps: 500,
      discountVnd: "0",
      lineSubtotalVnd: "24000000",
      lineNetVnd: "24000000",
      lineTaxVnd: "1200000",
      lineTotalVnd: "25200000",
      notes: null,
    },
  ],
  approvalSteps: [
    {
      id: stepId,
      purchaseOrderId: poId,
      revisionId: poRevId,
      stepNo: 1,
      requiredRole: "Approver",
      status: "APPROVED",
      approverId: otherApprover,
      approverName: "Minh Approver",
      reason: "Verified pricing",
      decidedAt: "2026-12-13T10:15:00Z",
    },
  ],
  dispatchAttempts: [
    {
      id: randomUUID(),
      purchaseOrderId: poId,
      revisionId: poRevId,
      simulationKey: "sim-key-001",
      status: "DISPATCHED",
      externalRef: "SIM-PO-2026-0001",
      payloadDigest: "b".repeat(64),
      errorCode: null,
      simulation: true,
      attemptedBy: person,
      createdAt: "2026-12-13T10:25:00Z",
      updatedAt: "2026-12-13T10:25:00Z",
    },
  ],
  simulationBanner: "SIMULATION - no real supplier contacted",
}

const sampleApproval: ApprovalQueueItem = {
  stepId,
  purchaseOrderId: poId,
  poNo: "PO-2026-0001",
  poVersion: 3,
  revisionId: poRevId,
  revisionNo: 1,
  snapshotHash: "a".repeat(64),
  supplierName: "Synthetic North Pharma",
  warehouseName: "Hanoi Main",
  totalVnd: "25200000",
  stepNo: 2,
  requiredApprovals: 2,
  completedApprovals: 1,
  requiredRole: "Approver",
  status: "PENDING",
  submittedBy: person,
  submittedAt: "2026-12-13T10:10:00Z",
  canApprove: false,
  blockReason: "SELF_APPROVAL_DENIED",
}

const budget = { strategy: "LOWEST_LANDED_COST", budgetVnd: "30000000" }
const confirmed = {
  ...budget,
  recommendationHash: "a".repeat(64),
  allocations: [{ requestLineId: reqLineId, offerId: randomUUID(), offerRevisionId: randomUUID(), allocatedPacks: 120 }],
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
            roles: ["Admin", "Buyer", "Approver"],
            permissions: ["catalog.read", "org.manage"],
          },
        ],
      },
    })
  }
  if (url.pathname === "/api/v1/organizations/" + org + "/select") return sendJson({ data: { id: org } })
  if (req.headers["x-organization-id"] !== org) return sendJson({ code: "FORBIDDEN" }, 403)
  if (url.pathname === "/api/v1/warehouses") return sendJson({ data: [], meta: { request_id: "w1", version: 1 } })
  if (url.pathname === "/api/v1/purchase-requests" && req.method === "GET") {
    return sendJson({ data: [sampleRequest], meta: { request_id: "pr1", version: 2, has_more: false } })
  }
  if (url.pathname === "/api/v1/purchase-requests/" + reqId + "/sourcing/preview" && req.method === "POST") {
    const input = JSON.parse(raw.toString())
    if (input.strategy !== "LOWEST_TOTAL_VND" && JSON.stringify(input) !== JSON.stringify(budget))
      return sendJson({ code: "INVALID" }, 422)
    return sendJson({
      data: {
        requestId: reqId,
        ...input,
        requestVersion: 2,
        ...(input.budgetVnd && { recommendationHash: confirmed.recommendationHash }),
        asOfDate: "2026-12-13",
        lines: [],
        subtotalVnd: "24000000",
        discountVnd: "0",
        netTotalVnd: "24000000",
        taxVnd: "1200000",
        shippingVnd: "0",
        totalVnd: "25200000",
        supplierCount: 1,
        warnings: [],
      },
      meta: { request_id: "sp1", version: 2 },
    })
  }
  if (url.pathname === "/api/v1/purchase-requests/" + reqId + "/sourcing/commit" && req.method === "POST") {
    if (req.headers["if-match"] !== '"2"' || raw.toString() !== JSON.stringify(confirmed))
      return sendJson({ code: "STALE_OFFER" }, 409)
    return sendJson(
      {
        data: {
          plan: { id: randomUUID(), requestId: reqId, ...budget, status: "COMMITTED", totalVnd: "25200000", allocationCount: 1, createdBy: person, createdAt: "2026-12-13T10:08:00Z" },
          purchaseRequest: { ...sampleRequest, status: "ALLOCATED", version: 3 },
          purchaseOrders: [samplePo],
          alreadyCommitted: false,
        },
        meta: { request_id: "sc1", version: 3 },
      },
      201,
    )
  }
  if (url.pathname === "/api/v1/purchase-orders/" + poId && req.method === "PATCH") {
    return sendJson({ data: { ...samplePo, version: 4 }, meta: { request_id: "po2", version: 4 } })
  }
  if (url.pathname === "/api/v1/purchase-orders/" + poId + "/dispatch" && req.method === "POST") {
    return sendJson({
      data: {
        purchaseOrder: samplePo,
        attempt: samplePoDetail.dispatchAttempts[0],
        reconciled: true,
        simulationBanner: "SIMULATION - no real supplier contacted",
      },
      meta: { request_id: "d1", version: 4 },
    })
  }
  if (url.pathname === "/api/v1/approvals" && req.method === "GET") {
    return sendJson({ data: [sampleApproval], meta: { request_id: "a1", version: 1, has_more: false } })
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

it("proxies WP07 purchase-requests, sourcing, purchase-orders PATCH/dispatch, and approvals via /api/master", async () => {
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
      await masterGet(
        new NextRequest(base + "/api/master/purchase-requests?status=OPEN", {
          headers: { host, cookie, "x-tenant": org },
        }),
      )
    ).status,
  ).toBe(200)

  const preview = await masterPost(
    new NextRequest(base + "/api/master/purchase-requests/" + reqId + "/sourcing/preview", {
      method: "POST",
      headers,
      body: JSON.stringify({ strategy: "LOWEST_TOTAL_VND" }),
    }),
  )
  expect(preview.status).toBe(200)

  const capped = await masterPost(
    new NextRequest(base + "/api/master/purchase-requests/" + reqId + "/sourcing/preview", {
      method: "POST",
      headers: { ...headers, "idempotency-key": randomUUID() },
      body: JSON.stringify(budget),
    }),
  )
  expect((await capped.json()).data).toMatchObject({
    ...budget,
    recommendationHash: confirmed.recommendationHash,
    requestVersion: 2,
  })

  const commitNoMatch = await masterPost(
    new NextRequest(base + "/api/master/purchase-requests/" + reqId + "/sourcing/commit", {
      method: "POST",
      headers,
      body: JSON.stringify(confirmed),
    }),
  )
  expect(commitNoMatch.status).toBe(428)

  const commitOk = await masterPost(
    new NextRequest(base + "/api/master/purchase-requests/" + reqId + "/sourcing/commit", {
      method: "POST",
      headers: { ...headers, "if-match": '"2"', "idempotency-key": randomUUID() },
      body: JSON.stringify(confirmed),
    }),
  )
  expect(commitOk.status).toBe(201)

  const patchPo = await masterPatch(
    new NextRequest(base + "/api/master/purchase-orders/" + poId, {
      method: "PATCH",
      headers: { ...headers, "if-match": '"3"', "idempotency-key": randomUUID() },
      body: JSON.stringify({ notes: "Updated" }),
    }),
  )
  expect(patchPo.status).toBe(200)

  const dispatchPo = await masterPost(
    new NextRequest(base + "/api/master/purchase-orders/" + poId + "/dispatch", {
      method: "POST",
      headers: { ...headers, "if-match": '"3"', "idempotency-key": randomUUID() },
      body: JSON.stringify({ reason: "Simulated send" }),
    }),
  )
  expect(dispatchPo.status).toBe(200)
  expect((await dispatchPo.json()).data.simulationBanner).toContain("SIMULATION")

  const approvals = await masterGet(
    new NextRequest(base + "/api/master/approvals?status=PENDING", {
      headers: { host, cookie, "x-tenant": org },
    }),
  )
  expect(approvals.status).toBe(200)
})

it("renders Purchase Requests, Purchase Orders with simulation banner, and Approvals with SoD block", () => {
  expect(servicePage("purchase-requests", ["catalog.read"], ["Buyer"])).toBe(true)
  expect(servicePage("approvals", ["catalog.read"], ["Approver"])).toBe(true)
  expect(servicePage("purchase-orders", ["catalog.read"], ["Catalog"])).toBe(false)

  const queryClient = new QueryClient()
  const tenantId = org
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "purchase-requests?limit=25"), {
    data: [sampleRequest],
    meta: { request_id: "r1", version: 2 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "purchase-requests/" + reqId), {
    data: sampleRequestDetail,
    meta: { request_id: "r2", version: 2 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "purchase-orders?limit=25"), {
    data: [samplePo],
    meta: { request_id: "p1", version: 3 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "purchase-orders/" + poId), {
    data: samplePoDetail,
    meta: { request_id: "p2", version: 3 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "purchase-orders/" + poId + "/revisions"), {
    data: [samplePoRevision],
    meta: { request_id: "p3", version: 3 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "approvals?limit=25"), {
    data: [sampleApproval],
    meta: { request_id: "a1", version: 1 },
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
        createElement(AppContext.Provider, { value: app }, createElement(Procurement)),
      ),
    )
  }

  const prHtml = renderView("/purchase-requests/" + reqId, ["Buyer"])
  expect(prHtml).toContain("PR-2026-0001")
  expect(prHtml).toContain("SYN-PM-0101")
  expect(prHtml).toContain("Preview sourcing")
  expect(prHtml).toContain('value="LOWEST_TOTAL_VND"')
  expect(prHtml).toContain('value="FASTEST_LEAD"')
  expect(prHtml).toContain('value="LOWEST_LANDED_COST"')
  expect(renderView("/purchase-requests/" + reqId, ["Approver"])).not.toContain("Preview sourcing")

  const poHtml = renderView("/purchase-orders/" + poId, ["Buyer", "Approver"])
  expect(poHtml).toContain("PO-2026-0001")
  expect(poHtml).toContain("25,200,000 ₫")
  expect(poHtml).toContain("SIM-PO-2026-0001")
  expect(poHtml).toContain("SIMULATION - no real supplier contacted")
  expect(poHtml).toContain("Minh Approver")

  const approvalsHtml = renderView("/approvals", ["Approver"])
  expect(approvalsHtml).toContain("PO-2026-0001")
  expect(approvalsHtml).toContain("25,200,000 ₫")
  expect(approvalsHtml).toContain("SELF_APPROVAL_DENIED")
})

it("deduplicates 2-step pending approvals per PO, keeps step 1 uncompleted when completedApprovals is 0, and localizes Approver role", () => {
  const twoStepPoId = randomUUID()
  const twoStepRevId = randomUUID()
  const basePending: ApprovalQueueItem = {
    ...sampleApproval,
    purchaseOrderId: twoStepPoId,
    poNo: "PO-00D580C61B",
    revisionId: twoStepRevId,
    totalVnd: "26250000",
    requiredApprovals: 2,
    completedApprovals: 0,
    canApprove: true,
    blockReason: null,
  }
  const singleStepPoId = randomUUID()
  const singleStep: ApprovalQueueItem = {
    ...basePending,
    stepId: randomUUID(),
    purchaseOrderId: singleStepPoId,
    poNo: "PO-99887766",
    revisionId: randomUUID(),
    totalVnd: "9975000",
    stepNo: 1,
    requiredApprovals: 1,
    completedApprovals: 0,
  }
  const queryClient = new QueryClient()
  queryClient.setQueryData(tenantQueryKey(org, "master", "approvals?limit=25"), {
    data: [
      { ...basePending, stepId: randomUUID(), stepNo: 2 },
      { ...basePending, stepId: randomUUID(), stepNo: 1 },
      singleStep,
    ],
    meta: { request_id: "dup-1", version: 1 },
  })
  const w = seed(org)
  const actor = { ...w.members[0]!, id: person, name: "Quản trị", roles: ["Approver"] as App["actor"]["roles"] }
  const app: App = {
    path: "/approvals",
    locale: "vi",
    w: { ...w, permissions: ["po.approve"] },
    session: { tenant: org, actor, csrf: "csrf", orgs: [], profiles: [], demo: false },
    actor,
    t: (_en, vi) => vi,
    date: (iso) => iso,
    money: (val) => formatVnd(val, "vi"),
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
  const html = renderToStaticMarkup(
    createElement(
      QueryClientProvider,
      { client: queryClient },
      createElement(AppContext.Provider, { value: app }, createElement(Procurement)),
    ),
  )
  expect(html.match(/PO-00D580C61B/g)?.length).toBe(1)
  expect(html).toContain(formatVnd("36225000", "vi"))
  expect(html).toContain("2 đơn chờ duyệt")
  expect(html).toContain("Bước 1 / 2 (Phê duyệt)")
  expect(html).not.toContain("Bước 2 / 2")
  expect(html).not.toContain("Hoàn tất")
})
