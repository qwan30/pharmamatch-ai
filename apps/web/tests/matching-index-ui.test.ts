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
import Catalog from "@/components/catalog"
import Documents from "@/components/documents"
import { AppContext, type App } from "@/lib/app"
import { formatVnd } from "@/lib/design/money"
import { tenantQueryKey } from "@/lib/query/keys"
import type { CatalogIndexStatus, Document, DocumentDetail, DocumentMatches } from "@/lib/core.generated"
import { seed } from "@/server/seed"

vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams() }))

const { privateKey, publicKey } = generateKeyPairSync("rsa", { modulusLength: 2048 })
const org = randomUUID()
const person = randomUUID()
const docId = randomUUID()
const runId = randomUUID()
const skuA = randomUUID()
const skuB = randomUUID()
const revA = randomUUID()
const revB = randomUUID()
const jobId = randomUUID()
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
  version: 4,
  filename: "canonical-4rows-quote.xlsx",
  declaredType: "SUPPLIER_QUOTE",
  contentType: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  detectedMime: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  sizeBytes: 24000,
  sha256: "a".repeat(64),
  status: "NEEDS_REVIEW",
  supplierId: null,
  duplicateOfId: null,
  uploadedBy: person,
  pageCount: 1,
  rejectionReason: null,
  createdAt: "2026-12-13T12:00:00Z",
  updatedAt: "2026-12-13T12:02:00Z",
}

const sampleMatches: DocumentMatches = {
  documentId: docId,
  runId,
  policyVersion: "identity-policy-v1",
  indexGeneration: "gen-0002",
  calibratedAutoEnabled: false,
  summary: {
    totalRows: 2,
    autoMatchedCount: 1,
    needsReviewCount: 0,
    unmatchedCount: 0,
    rejectedConflictCount: 1,
    manualMatchedCount: 0,
    excludedCount: 0,
    retrievalDegraded: true,
  },
  rows: [
    {
      rowId: randomUUID(),
      rowRevisionId: randomUUID(),
      sourceRowKey: "sheet1:r2",
      decision: "AUTO_MATCHED",
      decisionReason: "VERIFIED_IDENTIFIER",
      selectedSkuId: skuA,
      selectedSkuRevisionId: revA,
      calibratedPBps: null,
      usedExactFastPath: true,
      usedSemanticRetrieval: false,
      reasonCodes: ["VERIFIED_IDENTIFIER"],
      candidates: [
        {
          skuId: skuA,
          skuRevisionId: revA,
          skuCode: "SYN-PM-0101",
          skuRevisionNo: 1,
          brand: "Hapacol 500",
          exactMatch: true,
          bm25Rank: null,
          denseRank: null,
          fuzzyRank: null,
          rrfScoreBps: 10000,
          rerankerScoreBps: 10000,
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
      ],
    },
    {
      rowId: randomUUID(),
      rowRevisionId: randomUUID(),
      sourceRowKey: "sheet1:r3",
      decision: "REJECTED_CONFLICT",
      decisionReason: "STRENGTH_MISMATCH",
      selectedSkuId: null,
      selectedSkuRevisionId: null,
      calibratedPBps: null,
      usedExactFastPath: false,
      usedSemanticRetrieval: true,
      reasonCodes: ["STRENGTH_MISMATCH"],
      candidates: [
        {
          skuId: skuB,
          skuRevisionId: revB,
          skuCode: "SYN-PM-0102",
          skuRevisionNo: 1,
          brand: "Hapacol 650",
          exactMatch: false,
          bm25Rank: 1,
          denseRank: 1,
          fuzzyRank: 1,
          rrfScoreBps: 9200,
          rerankerScoreBps: 9400,
          calibratedPBps: null,
          gates: {
            G01: "PASS",
            G02: "FAIL",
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
    },
  ],
}

const sampleIndexStatus: CatalogIndexStatus = {
  activeGenerationId: randomUUID(),
  activeGeneration: "gen-0002",
  collectionName: "pm_catalog_gen_0002",
  status: "ACTIVE",
  indexedSkuCount: 12,
  activeSkuCount: 12,
  lagCount: 0,
  stale: false,
  lastPromotedAt: "2026-12-13T11:55:00Z",
  embeddingModel: "BAAI/bge-m3 (stub)",
  sparseModel: "bm25-vi-v1",
  rerankerModel: "BAAI/bge-reranker-v2-m3 (stub)",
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
            roles: ["Admin"],
            permissions: ["catalog.read", "document.read", "document.upload", "org.manage"],
          },
        ],
      },
    })
  }
  if (url.pathname === "/api/v1/organizations/" + org + "/select") return sendJson({ data: { id: org } })
  if (req.headers["x-organization-id"] !== org) return sendJson({ code: "FORBIDDEN" }, 403)
  if (url.pathname === "/api/v1/warehouses") return sendJson({ data: [], meta: { request_id: "w1", version: 1 } })
  if (url.pathname === "/api/v1/documents/" + docId + "/matches" && req.method === "GET") {
    return sendJson({ data: sampleMatches, meta: { request_id: "m1", version: 4 } })
  }
  if (url.pathname === "/api/v1/documents/" + docId + "/rematch" && req.method === "POST") {
    return sendJson({ data: { id: jobId, stage: "MATCH_ROWS", state: "PENDING" }, meta: { request_id: "m2", version: 5 } }, 202)
  }
  if (url.pathname === "/api/v1/catalog/index/status" && req.method === "GET") {
    return sendJson({ data: sampleIndexStatus, meta: { request_id: "i1", version: 2 } })
  }
  if (url.pathname === "/api/v1/catalog/index/rebuild" && req.method === "POST") {
    return sendJson({ data: { id: jobId, stage: "CATALOG_INDEX_REBUILD", state: "PENDING" }, meta: { request_id: "i2", version: 3 } }, 202)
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

it("proxies WP05 matches, rematch, and catalog index status/rebuild through /api/master with strict preconditions", async () => {
  const { cookie, csrf, host } = await signIn()
  const baseHeaders = {
    host,
    cookie,
    origin: base,
    "x-tenant": org,
    "x-csrf-token": csrf,
    "content-type": "application/json",
    "idempotency-key": randomUUID(),
  }

  const matchesRes = await masterGet(
    new NextRequest(base + "/api/master/documents/" + docId + "/matches", {
      headers: { host, cookie, "x-tenant": org },
    }),
  )
  expect(matchesRes.status).toBe(200)
  expect((await matchesRes.json()).data.policyVersion).toBe("identity-policy-v1")

  const rematchNoMatch = await masterPost(
    new NextRequest(base + "/api/master/documents/" + docId + "/rematch", {
      method: "POST",
      headers: baseHeaders,
      body: JSON.stringify({ reason: "Catalog updated" }),
    }),
  )
  expect(rematchNoMatch.status).toBe(428)

  const rematchOk = await masterPost(
    new NextRequest(base + "/api/master/documents/" + docId + "/rematch", {
      method: "POST",
      headers: { ...baseHeaders, "if-match": '"4"', "idempotency-key": randomUUID() },
      body: JSON.stringify({ reason: "Catalog updated" }),
    }),
  )
  expect(rematchOk.status).toBe(202)

  const indexStatus = await masterGet(
    new NextRequest(base + "/api/master/catalog/index/status", {
      headers: { host, cookie, "x-tenant": org },
    }),
  )
  expect(indexStatus.status).toBe(200)
  expect((await indexStatus.json()).data.activeGeneration).toBe("gen-0002")

  const rebuildOk = await masterPost(
    new NextRequest(base + "/api/master/catalog/index/rebuild", {
      method: "POST",
      headers: { ...baseHeaders, "idempotency-key": randomUUID() },
      body: JSON.stringify({ reason: "Routine reindex" }),
    }),
  )
  expect(rebuildOk.status).toBe(202)
})

it("renders Document hard-gate match decisions and Catalog index status with RBAC gating", () => {
  const queryClient = new QueryClient()
  const tenantId = org
  const detail: DocumentDetail = {
    document: sampleDoc,
    pages: [],
    scanResults: [],
    jobs: [],
  }
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "documents/" + docId), {
    data: detail,
    meta: { request_id: "d1", version: 4 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "documents/" + docId + "/matches"), {
    data: sampleMatches,
    meta: { request_id: "m1", version: 4 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "catalog/skus?limit=25"), {
    data: [],
    meta: { request_id: "c1", version: 1 },
  })
  queryClient.setQueryData(tenantQueryKey(tenantId, "master", "catalog/index/status"), {
    data: sampleIndexStatus,
    meta: { request_id: "i1", version: 2 },
  })

  function renderView(target: "documents" | "catalog", path: string, permissions: string[]) {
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
        createElement(AppContext.Provider, { value: app }, createElement(target === "documents" ? Documents : Catalog)),
      ),
    )
  }

  const docHtml = renderView("documents", "/documents/" + docId, ["document.read", "document.upload"])
  expect(docHtml).toContain("identity-policy-v1")
  expect(docHtml).toContain("SYN-PM-0101")
  expect(docHtml).toContain("SYN-PM-0102")
  expect(docHtml).toContain("STRENGTH_MISMATCH")
  expect(docHtml).toContain("G02")
  expect(docHtml).toContain("Exact ID fast path")
  expect(docHtml).toContain("Rematch")

  const catReadOnly = renderView("catalog", "/catalog", ["catalog.read"])
  expect(catReadOnly).toContain("gen-0002")
  expect(catReadOnly).toContain("12 / 12")
  expect(catReadOnly).not.toContain("Rebuild index")

  const catAdmin = renderView("catalog", "/catalog", ["catalog.read", "org.manage"])
  expect(catAdmin).toContain("Rebuild index")
})
