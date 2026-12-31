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
import Documents from "@/components/documents"
import Review from "@/components/review"
import { AppContext, type App } from "@/lib/app"
import { formatVnd } from "@/lib/design/money"
import { tenantQueryKey } from "@/lib/query/keys"
import type {
  Document,
  DocumentDetail,
  DocumentMatches,
  ReviewTask,
  ReviewTaskDetail,
} from "@/lib/core.generated"
import { seed } from "@/server/seed"

vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams() }))

const { privateKey, publicKey } = generateKeyPairSync("rsa", { modulusLength: 2048 })
const org = randomUUID()
const person = randomUUID()
const docId = randomUUID()
const taskId = randomUUID()
const rowId = randomUUID()
const rowRevId = randomUUID()
const skuOk = randomUUID()
const skuBlocked = randomUUID()
const revOk = randomUUID()
const revBlocked = randomUUID()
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

const sampleDoc: Document = {
  id: docId,
  version: 5,
  filename: "quote-review.xlsx",
  declaredType: "SUPPLIER_QUOTE",
  contentType: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  detectedMime: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  sizeBytes: 18400,
  sha256: "a".repeat(64),
  status: "READY",
  supplierId: null,
  duplicateOfId: null,
  uploadedBy: person,
  pageCount: 1,
  rejectionReason: null,
  createdAt: "2026-12-13T12:00:00Z",
  updatedAt: "2026-12-13T12:10:00Z",
}

const sampleTask: ReviewTask = {
  id: taskId,
  version: 2,
  documentId: docId,
  documentFilename: "quote-review.xlsx",
  rowId,
  rowRevisionId: rowRevId,
  sourceRowKey: "sheet1:r4",
  status: "IN_PROGRESS",
  priority: 1,
  reasonCodes: ["STRENGTH_MISMATCH"],
  claimedBy: person,
  claimedByName: "Linh",
  leaseUntil: "2026-12-13T12:30:00Z",
  selectedSkuId: null,
  selectedSkuRevisionId: null,
  exclusionCode: null,
  resolutionReason: null,
  resolvedBy: null,
  resolvedAt: null,
  createdAt: "2026-12-13T12:02:00Z",
  updatedAt: "2026-12-13T12:05:00Z",
}

const sampleTaskDetail: ReviewTaskDetail = {
  task: sampleTask,
  document: sampleDoc,
  row: {
    id: rowId,
    revisionNo: 2,
    sourceRowKey: "sheet1:r4",
    ordinal: 4,
    rawName: "Paracetamol 500mg Box 100",
    normalizedName: "paracetamol 500 mg tablet box 100",
    supplierSku: "SUP-PARA-500",
    barcode: null,
    brand: "Hapacol",
    ingredientsRaw: ["Paracetamol"],
    strengthRaw: ["500 mg"],
    dosageForm: "TABLET",
    route: "ORAL",
    releaseType: "IMMEDIATE",
    manufacturer: "DHG",
    packRaw: "Box 100",
    lotNumber: null,
    expiryDate: null,
    qtyPacks: 20,
    orderUnit: "BOX",
    unitPriceVnd: "95000",
    priceBasis: "NET",
    taxBps: 500,
    lineTotalVnd: "1900000",
    notes: null,
    provenance: "HUMAN_CORRECTED",
    confidenceBps: 10000,
    evidenceIds: ["ev-4"],
    warnings: [],
    issues: [],
    promptInjectionFlags: [],
  },
  revisions: [],
  evidenceAnchors: [
    {
      evidenceId: "ev-4",
      artifactId: null,
      sourceType: "XLSX_CELL",
      pageNo: 1,
      bboxMilli: [],
      sheetName: "Quote",
      cellRef: "B4:F4",
      spanStart: 0,
      spanEnd: 25,
      rawText: "Paracetamol 500mg Box 100",
      artifactSha256: "a".repeat(64),
    },
  ],
  matchCandidates: [
    {
      skuId: skuOk,
      skuRevisionId: revOk,
      skuCode: "SYN-PM-0101",
      skuRevisionNo: 1,
      brand: "Hapacol 500",
      exactMatch: false,
      bm25Rank: 1,
      denseRank: 1,
      fuzzyRank: 1,
      rrfScoreBps: 9500,
      rerankerScoreBps: 9600,
      calibratedPBps: null,
      gates: {
        G01: "PASS",
        G02: "PASS",
        G03: "PASS",
        G04: "PASS",
        G05: "PASS",
        G06: "PASS",
        G07: "PASS",
        G08: "PASS",
        G09: "PASS",
        G10: "PASS",
        G11: "PASS",
      },
      eligibleForAuto: true,
      rejectionReasons: [],
    },
    {
      skuId: skuBlocked,
      skuRevisionId: revBlocked,
      skuCode: "SYN-PM-0102",
      skuRevisionNo: 1,
      brand: "Hapacol 650",
      exactMatch: false,
      bm25Rank: 2,
      denseRank: 2,
      fuzzyRank: 2,
      rrfScoreBps: 9100,
      rerankerScoreBps: 9000,
      calibratedPBps: null,
      gates: {
        G01: "PASS",
        G02: "CONFLICT",
        G03: "PASS",
        G04: "PASS",
        G05: "PASS",
        G06: "PASS",
        G07: "PASS",
        G08: "PASS",
        G09: "PASS",
        G10: "PASS",
        G11: "PASS",
      },
      eligibleForAuto: false,
      rejectionReasons: ["STRENGTH_MISMATCH"],
    },
  ],
  actions: [
    {
      id: randomUUID(),
      taskId,
      actorId: person,
      actionType: "CLAIM",
      rowRevisionId: rowRevId,
      selectedSkuId: null,
      reason: "Reviewing OCR strength discrepancy",
      metadata: {},
      createdAt: "2026-12-13T12:05:00Z",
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
            roles: ["Reviewer"],
            permissions: ["document.read", "review.read", "review.decide", "review.apply"],
          },
        ],
      },
    })
  }
  if (url.pathname === "/api/v1/organizations/" + org + "/select") return sendJson({ data: { id: org } })
  if (req.headers["x-organization-id"] !== org) return sendJson({ code: "FORBIDDEN" }, 403)
  if (url.pathname === "/api/v1/warehouses") return sendJson({ data: [], meta: { request_id: "w1", version: 1 } })
  if (url.pathname === "/api/v1/review/tasks" && req.method === "GET") {
    return sendJson({ data: [sampleTask], meta: { request_id: "rt1", version: 2, has_more: false } })
  }
  if (url.pathname === "/api/v1/review/tasks/" + taskId && req.method === "GET") {
    return sendJson({ data: sampleTaskDetail, meta: { request_id: "rt2", version: 2 } })
  }
  if (url.pathname === "/api/v1/review/tasks/" + taskId + "/claim" && req.method === "POST") {
    return sendJson({ data: { ...sampleTask, version: 3 }, meta: { request_id: "rt3", version: 3 } })
  }
  if (url.pathname === "/api/v1/review/tasks/" + taskId + "/decide" && req.method === "POST") {
    return sendJson({
      data: {
        task: { ...sampleTask, status: "RESOLVED_MATCH", version: 4 },
        documentStatus: "READY",
        decision: "CONFIRM_MATCH",
        selectedSkuId: skuOk,
        selectedSkuRevisionId: revOk,
        failedGates: [],
      },
      meta: { request_id: "rt4", version: 4 },
    })
  }
  if (url.pathname === "/api/v1/documents/" + docId + "/apply" && req.method === "POST") {
    return sendJson({
      data: {
        documentId: docId,
        documentStatus: "APPLIED",
        declaredType: "SUPPLIER_QUOTE",
        appliedRowCount: 1,
        excludedRowCount: 0,
        createdOfferIds: [randomUUID()],
        updatedOfferIds: [],
        alreadyApplied: false,
      },
      meta: { request_id: "ap1", version: 6 },
    })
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

it("proxies WP06 review task and document apply routes through /api/master with If-Match preconditions", async () => {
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

  const listRes = await masterGet(
    new NextRequest(base + "/api/master/review/tasks?status=IN_PROGRESS&assignedToMe=true", {
      headers: { host, cookie, "x-tenant": org },
    }),
  )
  expect(listRes.status).toBe(200)
  expect((await listRes.json()).data).toHaveLength(1)

  const claimNoMatch = await masterPost(
    new NextRequest(base + "/api/master/review/tasks/" + taskId + "/claim", {
      method: "POST",
      headers,
      body: JSON.stringify({ leaseMinutes: 15 }),
    }),
  )
  expect(claimNoMatch.status).toBe(428)

  const claimOk = await masterPost(
    new NextRequest(base + "/api/master/review/tasks/" + taskId + "/claim", {
      method: "POST",
      headers: { ...headers, "if-match": '"2"', "idempotency-key": randomUUID() },
      body: JSON.stringify({ leaseMinutes: 15 }),
    }),
  )
  expect(claimOk.status).toBe(200)

  const decideOk = await masterPost(
    new NextRequest(base + "/api/master/review/tasks/" + taskId + "/decide", {
      method: "POST",
      headers: { ...headers, "if-match": '"3"', "idempotency-key": randomUUID() },
      body: JSON.stringify({ decision: "CONFIRM_MATCH", skuId: skuOk, reason: "Verified strength" }),
    }),
  )
  expect(decideOk.status).toBe(200)

  const applyOk = await masterPost(
    new NextRequest(base + "/api/master/documents/" + docId + "/apply", {
      method: "POST",
      headers: { ...headers, "if-match": '"5"', "idempotency-key": randomUUID() },
      body: JSON.stringify({ reason: "Apply confirmed quote" }),
    }),
  )
  expect(applyOk.status).toBe(200)
  expect((await applyOk.json()).data.documentStatus).toBe("APPLIED")
})

it("renders Review Center with INV-14 zero-override gating, CONFLICT danger pills, and Apply document action", () => {
  expect(servicePage("review", ["review.read"])).toBe(true)
  expect(servicePage("review", ["catalog.read"])).toBe(false)

  const queryClient = new QueryClient()
  const tenantId = org
  const detail: DocumentDetail = {
    document: sampleDoc,
    pages: [],
    scanResults: [],
    jobs: [],
  }
  const matches: DocumentMatches = {
    documentId: docId,
    runId: randomUUID(),
    policyVersion: "identity-policy-v1",
    indexGeneration: "gen-0002",
    calibratedAutoEnabled: false,
    summary: {
      totalRows: 1,
      autoMatchedCount: 0,
      needsReviewCount: 0,
      unmatchedCount: 0,
      rejectedConflictCount: 1,
      manualMatchedCount: 0,
      excludedCount: 0,
      retrievalDegraded: false,
    },
    rows: [
      {
        rowId,
        rowRevisionId: rowRevId,
        sourceRowKey: "sheet1:r4",
        decision: "REJECTED_CONFLICT",
        decisionReason: "STRENGTH_MISMATCH",
        selectedSkuId: null,
        selectedSkuRevisionId: null,
        calibratedPBps: null,
        usedExactFastPath: false,
        usedSemanticRetrieval: true,
        reasonCodes: ["STRENGTH_MISMATCH"],
        candidates: [sampleTaskDetail.matchCandidates[1]!],
      },
    ],
  }
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "review/tasks?limit=25"), {
    data: [sampleTask],
    meta: { request_id: "r1", version: 2 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "review/tasks/" + taskId), {
    data: sampleTaskDetail,
    meta: { request_id: "r2", version: 2 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "documents/" + docId), {
    data: detail,
    meta: { request_id: "d1", version: 5 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "documents/" + docId + "/matches"), {
    data: matches,
    meta: { request_id: "m1", version: 5 },
  })

  function renderView(target: "review" | "documents", path: string, permissions: string[]) {
    const w = seed(tenantId)
    const actor = { ...w.members[0]!, id: person, name: "Linh" }
    const app: App = {
      path,
      locale: "en",
      w: { ...w, permissions },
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
        createElement(AppContext.Provider, { value: app }, createElement(target === "review" ? Review : Documents)),
      ),
    )
  }

  expect(renderView("review", "/review", [])).toContain("Access restricted")
  const queueHtml = renderView("review", "/review", ["review.read"])
  expect(queueHtml).toContain("quote-review.xlsx")
  expect(queueHtml).toContain("sheet1:r4")
  expect(queueHtml).toContain("STRENGTH_MISMATCH")

  const taskHtml = renderView("review", "/review/" + taskId, ["review.read", "review.decide"])
  expect(taskHtml).toContain("Paracetamol 500mg Box 100")
  expect(taskHtml).toContain("SYN-PM-0101")
  expect(taskHtml).toContain("SYN-PM-0102")
  expect(taskHtml).toContain("badge danger\">G02:CONFLICT")
  expect(taskHtml).toContain("Confirm match")
  expect(taskHtml).toContain("Blocked by identity gate")
  expect(taskHtml).toContain("Exclude row")
  expect(taskHtml).toContain("Save correction")

  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "review/tasks/" + taskId), {
    data: {
      ...sampleTaskDetail,
      row: { ...sampleTaskDetail.row, issues: ["LINE_TOTAL_MISMATCH"], lineTotalVnd: "25000", priceBasis: null },
    },
    meta: { request_id: "r3", version: 3 },
  })
  const held = renderView("review", "/review/" + taskId, ["review.read", "review.decide"])
  expect(held).toContain("Check the quantity and unit price against the source total.")
  expect(held).toContain("25,000")
  expect(held).not.toContain("Confirm match")
  expect(held).toContain("G11:UNKNOWN")
  expect(held).not.toContain("G11:PASS")
  expect(held).toMatch(/name="unitPriceVnd"[^>]*value=""/)

  const docHtml = renderView("documents", "/documents/" + docId, ["document.read", "review.apply"])
  expect(docHtml).toContain("badge danger\">G02:CONFLICT")
  expect(docHtml).toContain("Apply document")
})
