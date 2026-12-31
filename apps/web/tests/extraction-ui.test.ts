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
import { GET as masterGet, PATCH as masterPatch } from "@/app/api/master/[...path]/route"
import { GET as storageDownload } from "@/app/api/storage/download/[token]/route"
import Documents from "@/components/documents"
import Operations from "@/components/operations"
import { AppContext, type App } from "@/lib/app"
import { formatVnd } from "@/lib/design/money"
import { tenantQueryKey } from "@/lib/query/keys"
import type { AiTrace, AiUsageSummary, Document, DocumentDetail, DocumentExtracted, Job } from "@/lib/core.generated"
import { seed } from "@/server/seed"

vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams({ job: jobId }) }))

const { privateKey, publicKey } = generateKeyPairSync("rsa", { modulusLength: 2048 })
const org = randomUUID()
const person = randomUUID()
const docId = randomUUID()
const runId = randomUUID()
const jobId = randomUUID()
const pngToken = "cap_token_page_png_1234567890abcd"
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
  version: 3,
  filename: "mixed-quote-vi.pdf",
  declaredType: "SUPPLIER_QUOTE",
  contentType: "application/pdf",
  detectedMime: "application/pdf",
  sizeBytes: 42000,
  sha256: "c".repeat(64),
  status: "NEEDS_REVIEW",
  supplierId: null,
  duplicateOfId: null,
  uploadedBy: person,
  pageCount: 2,
  rejectionReason: null,
  createdAt: "2026-12-13T11:00:00Z",
  updatedAt: "2026-12-13T11:02:00Z",
}

const sampleExtracted: DocumentExtracted = {
  document: sampleDoc,
  runs: [
    {
      id: runId,
      documentId: docId,
      runNo: 1,
      status: "COMPLETED",
      extractionMethod: "MIXED",
      parserVersion: "docling-2.0-stub",
      modelVersion: "stub-extract-v1",
      promptVersion: "extract-v1",
      isCurrent: true,
      createdAt: "2026-12-13T11:01:00Z",
      completedAt: "2026-12-13T11:02:00Z",
    },
  ],
  headers: [
    {
      documentType: "SUPPLIER_QUOTE",
      supplierName: "Synthetic Pharma North",
      referenceNo: "BG-2026-009",
      issueDate: "2026-12-13",
      validUntil: "2026-12-31",
      currency: "VND",
      netTotalVnd: "1900000",
      taxTotalVnd: "95000",
      grossTotalVnd: "1995000",
      evidenceIds: ["ev-hdr-1"],
      provenance: "DETERMINISTIC",
      confidenceBps: 9400,
    },
  ],
  pages: [
    {
      pageNo: 1,
      routing: "DOCLING",
      widthPx: 1240,
      heightPx: 1754,
      rotationDeg: 0,
      artifactKey: "pages/1.png",
      checksum: "d".repeat(64),
      textQualityBps: 9600,
      previewPath: "/api/v1/documents/" + docId + "/pages/1/image-url",
    },
    {
      pageNo: 2,
      routing: "PADDLEOCR",
      widthPx: 1240,
      heightPx: 1754,
      rotationDeg: 90,
      artifactKey: "pages/2.png",
      checksum: "e".repeat(64),
      textQualityBps: 7200,
      previewPath: "/api/v1/documents/" + docId + "/pages/2/image-url",
    },
  ],
  extractedRows: [
    {
      id: randomUUID(),
      revisionNo: 1,
      sourceRowKey: "p1:r1",
      ordinal: 1,
      rawName: "Paracetamol 500mg Hộp 100 viên",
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
      packRaw: "Box 100 tablets",
      lotNumber: "LOT-26A",
      expiryDate: "2028-06-30",
      qtyPacks: null,
      orderUnit: "BOX",
      unitPriceVnd: "95000",
      priceBasis: "NET",
      taxBps: 500,
      lineTotalVnd: null,
      notes: "Blank qty preserved as unknown",
      provenance: "DETERMINISTIC",
      confidenceBps: 9500,
      evidenceIds: ["ev-row-1"],
      warnings: ["FORMULA_MISSING_CACHED_VALUE"],
      issues: [],
      promptInjectionFlags: ["IGNORE_PREVIOUS_INSTRUCTIONS"],
    },
  ],
  evidenceAnchors: [
    {
      evidenceId: "ev-hdr-1",
      artifactId: null,
      sourceType: "PDF_NATIVE",
      pageNo: 1,
      bboxMilli: [50, 40, 450, 110],
      sheetName: null,
      cellRef: null,
      spanStart: 0,
      spanEnd: 32,
      rawText: "Synthetic Pharma North BG-2026-009",
      artifactSha256: "c".repeat(64),
    },
    {
      evidenceId: "ev-row-1",
      artifactId: null,
      sourceType: "XLSX_CELL",
      pageNo: 1,
      bboxMilli: [60, 220, 920, 265],
      sheetName: "Quote",
      cellRef: "B4:F4",
      spanStart: 0,
      spanEnd: 44,
      rawText: "Paracetamol 500mg | 95.000đ | qty blank",
      artifactSha256: "c".repeat(64),
    },
  ],
  extractionSummary: {
    extractionMethod: "MIXED",
    extractionStatus: "EXTRACTION_INCOMPLETE",
    confidenceBps: 9200,
    pageCount: 2,
    rowCount: 1,
    blockingIssueCount: 0,
    warningCount: 1,
    warnings: ["FORMULA_MISSING_CACHED_VALUE"],
    promptInjectionFlags: ["IGNORE_PREVIOUS_INSTRUCTIONS"],
    issues: [
      {
        code: "FORMULA_MISSING_CACHED_VALUE",
        severity: "WARNING",
        scope: "ROW",
        message: "Formula cell had no cached value; left null for review.",
      },
    ],
  },
}

const sampleUsage: AiUsageSummary = {
  day: "2026-12-13",
  dailyTokenCap: 250000,
  usedInputTokens: 4200,
  usedOutputTokens: 1100,
  reservedTokens: 500,
  remainingTokens: 244200,
  totalCalls: 3,
  estimatedCostMicroUsd: 1450,
  events: [
    {
      id: randomUUID(),
      documentId: docId,
      jobId,
      runId,
      callId: "call-001",
      attemptNo: 1,
      attemptCount: 1,
      stage: "DOCUMENT_EXTRACT",
      provider: "stub",
      model: "stub-extract-v1",
      promptVersion: "extract-v1",
      status: "SUCCEEDED",
      inputTokens: 1400,
      outputTokens: 350,
      cacheTokens: 0,
      latencyMs: 120,
      estimatedCostMicroUsd: 450,
      fallbackUsed: false,
      fallbackReason: null,
      policyVersion: "provider-policy-v1",
      repairUsed: true,
      errorCode: null,
      createdAt: "2026-12-13T11:01:30Z",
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
  if (url.pathname === "/api/v1/documents/download/" + pngToken && req.method === "GET") {
    res.writeHead(200, { "content-type": "image/png" })
    return res.end(Buffer.from([0x89, 0x50, 0x4e, 0x47]))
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
            roles: ["Admin"],
            permissions: ["document.read", "document.upload", "job.inspect", "job.retry", "audit.read"],
          },
        ],
      },
    })
  }
  if (url.pathname === "/api/v1/organizations/" + org + "/select") return sendJson({ data: { id: org } })
  if (req.headers["x-organization-id"] !== org) return sendJson({ code: "FORBIDDEN" }, 403)
  if (url.pathname === "/api/v1/warehouses") return sendJson({ data: [], meta: { request_id: "w1", version: 1 } })
  if (url.pathname === "/api/v1/documents/" + docId + "/extracted") {
    return sendJson({ data: sampleExtracted, meta: { request_id: "ex1", version: 3 } })
  }
  if (url.pathname === "/api/v1/documents/" + docId + "/pages/1/image-url") {
    return sendJson({
      data: {
        documentId: docId,
        method: "GET",
        url: base + "/api/v1/documents/download/" + pngToken,
        path: "/api/v1/documents/download/" + pngToken,
        token: pngToken,
        contentType: "image/png",
        filename: "page-1.png",
        expiresAt: "2026-12-13T11:15:00Z",
        expiresInSeconds: 300,
      },
      meta: { request_id: "pg1", version: 3 },
    })
  }
  if (url.pathname === "/api/v1/ai/trace") {
    return sendJson({ data: Object.fromEntries(url.searchParams), meta: { request_id: "t1", version: 1 } })
  }
  if (url.pathname === "/api/v1/ai/usage") {
    return sendJson({ data: sampleUsage, meta: { request_id: "u1", version: 1, has_more: false } })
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

it("accepts only exact tenant-scoped trace lookups without pagination", async () => {
  const { cookie, host } = await signIn()
  const lookup = (query: string, tenant = org) =>
    masterGet(new NextRequest(base + "/api/master/ai/trace?" + query, {
      headers: { cookie, host, "x-tenant": tenant },
    }))
  for (const [kind, id] of [["document", docId], ["job", jobId], ["request", "trace_42.a-b"]]) {
    const response = await lookup(`kind=${kind}&id=${id}`)
    expect(response.status).toBe(200)
    expect(response.headers.get("cache-control")).toContain("no-store")
    expect((await response.json()).data).toEqual({ kind, id })
  }
  expect((await lookup("kind=job&id=" + jobId, randomUUID())).status).toBe(403)
  for (const q of [
    "kind=job&id=invalid", "kind=document", "kind=request&id=bad%20value", "kind=request&id=a&id=b",
    "kind=request&id=" + "a".repeat(81), "kind=job&id=" + jobId + "&limit=5", "kind=other&id=" + jobId,
  ]) expect((await lookup(q)).status).toBe(400)
})

it("proxies WP04 extracted, page image-url, and ai/usage routes through /api/master and streams page PNGs safely", async () => {
  const { cookie, csrf, host } = await signIn()
  const authHeaders = { host, cookie, "x-tenant": org }

  const extractedRes = await masterGet(
    new NextRequest(base + "/api/master/documents/" + docId + "/extracted", { headers: authHeaders }),
  )
  expect(extractedRes.status).toBe(200)
  expect((await extractedRes.json()).data.extractionSummary.rowCount).toBe(1)

  const pageUrlRes = await masterGet(
    new NextRequest(base + "/api/master/documents/" + docId + "/pages/1/image-url", { headers: authHeaders }),
  )
  expect(pageUrlRes.status).toBe(200)
  expect((await pageUrlRes.json()).data.token).toBe(pngToken)

  const pngRes = await storageDownload(
    new NextRequest(base + "/api/storage/download/" + pngToken, { headers: { host, cookie } }),
    { params: Promise.resolve({ token: pngToken }) },
  )
  expect(pngRes.status).toBe(200)
  expect(pngRes.headers.get("content-type")).toBe("image/png")
  expect(pngRes.headers.get("cache-control")).toContain("no-store")
  expect(pngRes.headers.get("x-content-type-options")).toBe("nosniff")

  const usageRes = await masterGet(
    new NextRequest(base + "/api/master/ai/usage?day=2026-12-13&stage=DOCUMENT_EXTRACT", { headers: authHeaders }),
  )
  expect(usageRes.status).toBe(200)
  expect((await usageRes.json()).data.dailyTokenCap).toBe(250000)

  const badFilter = await masterGet(
    new NextRequest(base + "/api/master/ai/usage?tenant=other", { headers: authHeaders }),
  )
  expect(badFilter.status).toBe(400)

  const badPatch = await masterPatch(
    new NextRequest(base + "/api/master/ai/usage", {
      method: "PATCH",
      headers: {
        ...authHeaders,
        origin: base,
        "x-csrf-token": csrf,
        "idempotency-key": randomUUID(),
        "if-match": '"1"',
        "content-type": "application/json",
      },
      body: JSON.stringify({}),
    }),
  )
  expect(badPatch.status).toBe(404)
})

it("renders 3-panel Document extraction workspace and RBAC-gated AI usage panel", () => {
  const queryClient = new QueryClient()
  const tenantId = org
  const detail: DocumentDetail = {
    document: sampleDoc,
    pages: [],
    scanResults: [],
    jobs: [],
  }
  const job: Job = {
    id: jobId,
    version: 1,
    entityType: "DOCUMENT",
    entityId: docId,
    runId,
    stage: "DOCUMENT_EXTRACT",
    chunkId: "0",
    queue: "extract",
    state: "SUCCEEDED",
    generation: 1,
    fenceToken: 1,
    attemptCount: 1,
    maxAttempts: 4,
    leaseOwner: "worker-extract-01",
    leaseUntil: null,
    dueAt: "2026-12-13T11:01:00Z",
    lastDispatchedAt: "2026-12-13T11:01:05Z",
    inputHash: "f".repeat(64),
    lastErrorCode: null,
    lastErrorMessage: null,
    traceId: "4bf92f3577b34da6a3ce929d0e0e4736",
    requestedBy: person,
    createdAt: "2026-12-13T11:01:00Z",
    updatedAt: "2026-12-13T11:02:00Z",
  }
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "documents/" + docId), {
    data: detail,
    meta: { request_id: "d1", version: 3 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "documents/" + docId + "/extracted"), {
    data: sampleExtracted,
    meta: { request_id: "e1", version: 3 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "documents/" + docId + "/pages/1/image-url"), {
    data: {
      documentId: docId,
      method: "GET",
      url: base + "/api/v1/documents/download/" + pngToken,
      path: "/api/v1/documents/download/" + pngToken,
      token: pngToken,
      contentType: "image/png",
      filename: "page-1.png",
      expiresAt: "2026-12-13T11:15:00Z",
      expiresInSeconds: 300,
    },
    meta: { request_id: "p1", version: 3 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "jobs?limit=25"), {
    data: [job],
    meta: { request_id: "j1", version: 1 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "ai/usage"), {
    data: sampleUsage,
    meta: { request_id: "u1", version: 1 },
  })

  const trace: AiTrace = {
    entityType: "DOCUMENT", entityId: docId, requestIds: ["trace_42.a-b"], requestsTruncated: false, documentReasons: [],
    jobs: [{
      id: jobId, stage: "DOCUMENT_EXTRACT", state: "SUCCEEDED", runId, traceId: "a".repeat(32),
      generation: 1, createdAt: job.createdAt, attemptsTruncated: false,
      attempts: [{
        attemptNo: 1, generation: 1, outcome: "SUCCEEDED", startedAt: job.createdAt,
        finishedAt: job.updatedAt, durationMs: 29, queueWaitMs: 11, errorClass: null, errorCode: null,
        observations: [{ stage: "OCR", status: "SKIPPED", calls: 0, durationMs: 0 }],
      }],
    }],
    jobsTruncated: false, usageVisible: true, providerCalls: [], callsTruncated: false,
    usage: { calls: 2, inputTokens: 800, outputTokens: 220, cacheTokens: 100, cacheRateBps: 1250,
      estimatedCostMicroUsd: 5, fallbackCalls: 1, repairCalls: 0 },
    documentStatus: "NEEDS_REVIEW", documentType: "SUPPLIER_QUOTE", pageCount: 1, inputBytes: 300,
    currentRunId: runId, extractionMethod: "CSV_DETERMINISTIC", parserVersion: "v1", modelVersion: "stub",
    confidenceBps: 9300, retrievalDegraded: false, rowCount: 1, rowsTruncated: false,
    rows: [{ ordinal: 1, confidenceBps: 9100, evidenceCount: 1, decision: "NEEDS_REVIEW",
      reasons: ["LINE_TOTAL_MISMATCH"], candidateCount: 2, topScoreBps: 7800, failedGates: ["G11"], exact: false }],
  }
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "ai/trace?kind=job&id=" + jobId), {
    data: trace, meta: { request_id: "t1", version: 1 },
  })

  function renderView(target: "documents" | "operations", path: string, permissions: string[]) {
    const w = seed(tenantId)
    const actor = w.members[0]!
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
        createElement(AppContext.Provider, { value: app }, createElement(target === "documents" ? Documents : Operations)),
      ),
    )
  }

  const docHtml = renderView("documents", "/documents/" + docId, ["document.read"])
  expect(docHtml).toContain("Synthetic Pharma North")
  expect(docHtml).toContain("1,995,000 ₫")
  expect(docHtml).toContain("Paracetamol 500mg Hộp 100 viên")
  expect(docHtml).toContain("95,000 ₫")
  expect(docHtml).toContain("IGNORE_PREVIOUS_INSTRUCTIONS")
  expect(docHtml).toContain("FORMULA_MISSING_CACHED_VALUE")
  expect(docHtml).toContain("B4:F4")
  expect(docHtml).toContain("/api/storage/download/" + pngToken)
  expect(docHtml).toContain("docling-2.0-stub")

  const opsNoAudit = renderView("operations", "/operations/jobs", ["job.inspect"])
  expect(opsNoAudit).toContain("DOCUMENT_EXTRACT")
  expect(opsNoAudit).not.toContain("Daily AI token budget")
  expect(opsNoAudit).not.toContain('data-testid="trace-usage"')

  const opsWithAudit = renderView("operations", "/operations/jobs", ["job.inspect", "audit.read"])
  expect(opsWithAudit).toContain('data-testid="trace-result"')
  expect(opsWithAudit).toContain("trace_42.a-b")
  expect(opsWithAudit).toContain("11 ms")
  expect(opsWithAudit).toContain("Skipped")
  expect(opsWithAudit).toContain("12.5%")
  expect(opsWithAudit).toContain("0.000005")
  expect(opsWithAudit).toContain("78%")
  expect(opsWithAudit).toContain("G11")
  expect(opsWithAudit).toContain("Check the quantity")
  expect(opsWithAudit).toContain("Daily AI token budget")
  expect(opsWithAudit).toContain("250,000")
  expect(opsWithAudit).toContain("244,200")
  expect(opsWithAudit).toContain("stub-extract-v1")
})
