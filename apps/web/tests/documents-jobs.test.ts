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
import { GET as eventsGet } from "@/app/api/events/route"
import { PUT as storageUpload } from "@/app/api/storage/upload/[token]/route"
import { GET as storageDownload } from "@/app/api/storage/download/[token]/route"
import { servicePage } from "@/components/nav"
import Documents from "@/components/documents"
import { resolveContentType } from "@/components/documents/upload"
import Operations from "@/components/operations"
import { AppContext, type App } from "@/lib/app"
import { tenantQueryKey } from "@/lib/query/keys"
import type { Document, DocumentDetail, Job, JobDetail } from "@/lib/core.generated"
import { seed } from "@/server/seed"

const { privateKey, publicKey } = generateKeyPairSync("rsa", { modulusLength: 2048 })
const org = randomUUID()
const stranger = randomUUID()
const person = randomUUID()
const docId = randomUUID()
const dupDocId = randomUUID()
const jobId = randomUUID()
const runId = randomUUID()
const capToken = "cap_token_valid_1234567890abcdef"
const htmlToken = "cap_token_html_1234567890abcdef"
const client = "workspace"

let base = ""
let nonce = ""
let challenge = ""
let access = ""
let refresh = ""
let revokedEvents = false
const calls: { method: string; path: string; headers: Record<string, string | undefined>; bodyLen: number }[] = []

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
  version: 2,
  filename: "supplier-quote-2026.pdf",
  declaredType: "SUPPLIER_QUOTE",
  contentType: "application/pdf",
  detectedMime: "application/pdf",
  sizeBytes: 18452,
  sha256: "a".repeat(64),
  status: "QUARANTINED",
  supplierId: null,
  duplicateOfId: null,
  uploadedBy: person,
  pageCount: 2,
  rejectionReason: null,
  createdAt: "2026-12-13T10:00:00Z",
  updatedAt: "2026-12-13T10:01:00Z",
}

const rejectedDoc: Document = {
  ...sampleDoc,
  id: dupDocId,
  version: 3,
  filename: "malicious-macro.pdf",
  status: "REJECTED",
  rejectionReason: "PDF_ACTIVE_CONTENT",
  duplicateOfId: docId,
}

const sampleJob: Job = {
  id: jobId,
  version: 4,
  entityType: "DOCUMENT",
  entityId: docId,
  runId,
  stage: "DOCUMENT_SCAN",
  chunkId: "0",
  queue: "scan",
  state: "DEAD_LETTER",
  generation: 1,
  fenceToken: 3,
  attemptCount: 2,
  maxAttempts: 4,
  leaseOwner: "worker-scan-01",
  leaseUntil: "2026-12-13T10:05:00Z",
  dueAt: "2026-12-13T10:02:00Z",
  lastDispatchedAt: "2026-12-13T10:01:30Z",
  inputHash: "b".repeat(64),
  lastErrorCode: "STALE_FENCE",
  lastErrorMessage: "Worker lease expired before commit",
  traceId: "4bf92f3577b34da6a3ce929d0e0e4736",
  requestedBy: person,
  createdAt: "2026-12-13T10:00:10Z",
  updatedAt: "2026-12-13T10:03:00Z",
}

const server = createServer(async (req, res) => {
  const chunks: Buffer[] = []
  for await (const chunk of req) chunks.push(chunk)
  const raw = Buffer.concat(chunks)
  const url = new URL(req.url!, base)
  const send = (value: unknown, status = 200) => {
    res.writeHead(status, { "content-type": "application/json" })
    res.end(JSON.stringify(value))
  }
  switch (url.pathname) {
    case "/.well-known/openid-configuration":
      return send({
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
      return send({
        keys: [{ ...publicKey.export({ format: "jwk" }), kid: "primary", alg: "RS256", use: "sig" }],
      })
    case "/token": {
      const form = new URLSearchParams(raw.toString())
      if (form.get("grant_type") === "refresh_token") {
        access = randomUUID()
        return send({ access_token: access, token_type: "Bearer", expires_in: 180 })
      }
      const verifier = form.get("code_verifier") ?? ""
      if (createHash("sha256").update(verifier).digest("base64url") !== challenge) return send({}, 400)
      access = randomUUID()
      refresh = randomUUID()
      return send({
        access_token: access,
        refresh_token: refresh,
        id_token: idToken(),
        token_type: "Bearer",
        expires_in: 180,
      })
    }
  }
  calls.push({
    method: req.method ?? "GET",
    path: url.pathname + url.search,
    headers: {
      authorization: req.headers.authorization,
      tenant: String(req.headers["x-organization-id"] ?? ""),
      ifMatch: req.headers["if-match"],
      idempotency: String(req.headers["idempotency-key"] ?? ""),
      lastEventId: String(req.headers["last-event-id"] ?? ""),
      contentType: req.headers["content-type"],
    },
    bodyLen: raw.byteLength,
  })
  if (url.pathname === "/api/v1/documents/upload/" + capToken && req.method === "PUT") {
    return send(
      {
        data: {
          documentId: docId,
          objectKey: "quarantine/" + org + "/" + docId,
          sizeBytes: raw.byteLength,
          sha256: createHash("sha256").update(raw).digest("hex"),
          contentType: req.headers["content-type"] ?? "application/octet-stream",
          uploadedAt: "2026-12-13T10:00:05Z",
        },
        meta: { request_id: "req-up", version: 1 },
      },
      200,
    )
  }
  if (url.pathname === "/api/v1/documents/download/" + capToken && req.method === "GET") {
    res.writeHead(200, {
      "content-type": "application/pdf",
      "content-disposition": 'attachment; filename="quote.pdf"',
    })
    return res.end(Buffer.from("%PDF-1.7 synthetic"))
  }
  if (url.pathname === "/api/v1/documents/download/" + htmlToken && req.method === "GET") {
    res.writeHead(200, { "content-type": "text/html" })
    return res.end("<script>alert(1)</script>")
  }
  if (req.headers.authorization !== "Bearer " + access) return send({ code: "SESSION" }, 401)
  if (url.pathname === "/api/v1/me") {
    return send({
      data: {
        actor: { id: person, name: "Linh" },
        memberships: [
          {
            id: org,
            name: "North pharmacy",
            active: true,
            roles: ["Admin"],
            permissions: ["document.read", "document.upload", "job.inspect", "job.retry"],
          },
        ],
      },
    })
  }
  if (url.pathname === "/api/v1/organizations/" + org + "/select") return send({ data: { id: org } })
  if (req.headers["x-organization-id"] !== org) return send({ code: "FORBIDDEN" }, 403)
  if (url.pathname === "/api/v1/warehouses" && req.method === "GET") {
    return send({ data: [], meta: { request_id: "req-wh", version: 1, has_more: false } })
  }
  if (url.pathname === "/api/v1/events" && req.method === "GET") {
    if (revokedEvents) return send({ code: "SESSION" }, 401)
    res.writeHead(200, {
      "content-type": "text/event-stream",
      "cache-control": "private, no-store",
    })
    res.write(
      `id: evt-1\nevent: document.scan.passed.v1\ndata: ${JSON.stringify({
        event_type: "document.scan.passed.v1",
        tenant_id: org,
        aggregate_id: docId,
      })}\n\n`,
    )
    return res.end()
  }
  if (url.pathname === "/api/v1/documents/upload-url" && req.method === "POST") {
    return send(
      {
        data: {
          document: { ...sampleDoc, status: "UPLOADING", version: 1 },
          upload: {
            method: "PUT",
            url: base + "/api/v1/documents/upload/" + capToken,
            path: "/api/v1/documents/upload/" + capToken,
            token: capToken,
            expiresAt: "2026-12-13T10:15:00Z",
            expiresInSeconds: 900,
            maxBytes: 26214400,
            requiredHeaders: { "Content-Type": "application/pdf" },
          },
        },
        meta: { request_id: "req-1", version: 1 },
      },
      201,
    )
  }
  if (url.pathname === "/api/v1/documents/" + docId + "/finalize" && req.method === "POST") {
    return send(
      {
        data: { document: sampleDoc, job: sampleJob, duplicateOfId: null },
        meta: { request_id: "req-2", version: 2 },
      },
      202,
    )
  }
  if (url.pathname === "/api/v1/documents" && req.method === "GET") {
    return send({ data: [sampleDoc], meta: { request_id: "req-3", version: 2, has_more: false } })
  }
  if (url.pathname === "/api/v1/documents/" + docId && req.method === "GET") {
    return send({
      data: { document: sampleDoc, pages: [], scanResults: [], jobs: [sampleJob] },
      meta: { request_id: "req-4", version: 2 },
    })
  }
  if (url.pathname === "/api/v1/documents/" + docId + "/preview-url" && req.method === "GET") {
    return send({
      data: {
        documentId: docId,
        method: "GET",
        url: base + "/api/v1/documents/download/" + capToken,
        path: "/api/v1/documents/download/" + capToken,
        token: capToken,
        contentType: "application/pdf",
        filename: "supplier-quote-2026.pdf",
        expiresAt: "2026-12-13T10:15:00Z",
        expiresInSeconds: 300,
      },
      meta: { request_id: "req-5", version: 2 },
    })
  }
  if (url.pathname === "/api/v1/jobs" && req.method === "GET") {
    return send({ data: [sampleJob], meta: { request_id: "req-6", version: 4, has_more: false } })
  }
  if (url.pathname === "/api/v1/jobs/" + jobId && req.method === "GET") {
    return send({
      data: { job: sampleJob, attempts: [] },
      meta: { request_id: "req-7", version: 4 },
    })
  }
  if (url.pathname === "/api/v1/jobs/" + jobId + "/retry" && req.method === "POST") {
    return send({ data: { ...sampleJob, state: "PENDING", version: 5 }, meta: { request_id: "req-8", version: 5 } }, 202)
  }
  if (url.pathname === "/api/v1/jobs/" + jobId + "/cancel" && req.method === "POST") {
    return send({ data: { ...sampleJob, state: "CANCELLED", version: 5 }, meta: { request_id: "req-9", version: 5 } }, 200)
  }
  return send({ code: "NOT_FOUND" }, 404)
})

beforeAll(async () => {
  await new Promise<void>((ok) => server.listen(0, "127.0.0.1", ok))
  const addr = server.address()
  if (!addr || typeof addr === "string") throw new Error("missing loopback server")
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

async function signInWithTenant() {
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

it("proxies WP03 document and job endpoints through /api/master with strict preconditions and allowlists", async () => {
  const { cookie, csrf, host } = await signInWithTenant()
  const headers = {
    host,
    cookie,
    origin: base,
    "x-tenant": org,
    "x-csrf-token": csrf,
    "content-type": "application/json",
    "idempotency-key": randomUUID(),
  }
  const initRes = await masterPost(
    new NextRequest(base + "/api/master/documents/upload-url", {
      method: "POST",
      headers,
      body: JSON.stringify({
        filename: "quote.pdf",
        contentType: "application/pdf",
        sizeBytes: 128,
        declaredType: "SUPPLIER_QUOTE",
      }),
    }),
  )
  expect(initRes.status).toBe(201)
  expect((await initRes.json()).data.upload.token).toBe(capToken)

  const missingMatch = await masterPost(
    new NextRequest(base + "/api/master/documents/" + docId + "/finalize", {
      method: "POST",
      headers,
      body: JSON.stringify({ sha256: "a".repeat(64) }),
    }),
  )
  expect(missingMatch.status).toBe(428)

  const finRes = await masterPost(
    new NextRequest(base + "/api/master/documents/" + docId + "/finalize", {
      method: "POST",
      headers: { ...headers, "if-match": '"1"', "idempotency-key": randomUUID() },
      body: JSON.stringify({ sha256: "a".repeat(64) }),
    }),
  )
  expect(finRes.status).toBe(202)

  const listDocs = await masterGet(
    new NextRequest(base + "/api/master/documents?status=QUARANTINED&declaredType=SUPPLIER_QUOTE&q=quote", {
      headers: { host, cookie, "x-tenant": org },
    }),
  )
  expect(listDocs.status).toBe(200)

  const previewUrl = await masterGet(
    new NextRequest(base + "/api/master/documents/" + docId + "/preview-url", {
      headers: { host, cookie, "x-tenant": org },
    }),
  )
  expect(previewUrl.status).toBe(200)

  const badPatch = await masterPatch(
    new NextRequest(base + "/api/master/documents/" + docId, {
      method: "PATCH",
      headers: { ...headers, "if-match": '"2"' },
      body: JSON.stringify({}),
    }),
  )
  expect(badPatch.status).toBe(404)

  const listJobs = await masterGet(
    new NextRequest(base + "/api/master/jobs?state=DEAD_LETTER&stage=DOCUMENT_SCAN", {
      headers: { host, cookie, "x-tenant": org },
    }),
  )
  expect(listJobs.status).toBe(200)

  const retryJob = await masterPost(
    new NextRequest(base + "/api/master/jobs/" + jobId + "/retry", {
      method: "POST",
      headers: { ...headers, "if-match": '"4"', "idempotency-key": randomUUID() },
      body: JSON.stringify({ reason: "Transient worker restart" }),
    }),
  )
  expect(retryJob.status).toBe(202)
  expect(calls.at(-1)).toMatchObject({
    method: "POST",
    path: "/api/v1/jobs/" + jobId + "/retry",
    headers: expect.objectContaining({ ifMatch: '"4"' }),
  })
})

it("streams capability uploads and sanitized downloads via /api/storage BFF routes", async () => {
  const { cookie, csrf, host } = await signInWithTenant()
  const payload = Buffer.from("%PDF-1.7 test-bytes")
  const unauth = await storageUpload(
    new NextRequest(base + "/api/storage/upload/" + capToken, {
      method: "PUT",
      headers: { host, origin: base, "x-tenant": org, "x-csrf-token": csrf, "content-type": "application/pdf" },
      body: payload,
    }),
    { params: Promise.resolve({ token: capToken }) },
  )
  expect(unauth.status).toBe(401)

  const wrongTenant = await storageUpload(
    new NextRequest(base + "/api/storage/upload/" + capToken, {
      method: "PUT",
      headers: {
        host,
        cookie,
        origin: base,
        "x-tenant": stranger,
        "x-csrf-token": csrf,
        "content-type": "application/pdf",
      },
      body: payload,
    }),
    { params: Promise.resolve({ token: capToken }) },
  )
  expect(wrongTenant.status).toBe(403)

  const badToken = await storageUpload(
    new NextRequest(base + "/api/storage/upload/bad", {
      method: "PUT",
      headers: {
        host,
        cookie,
        origin: base,
        "x-tenant": org,
        "x-csrf-token": csrf,
        "content-type": "application/pdf",
      },
      body: payload,
    }),
    { params: Promise.resolve({ token: "../escape" }) },
  )
  expect(badToken.status).toBe(400)

  const okUpload = await storageUpload(
    new NextRequest(base + "/api/storage/upload/" + capToken, {
      method: "PUT",
      headers: {
        host,
        cookie,
        origin: base,
        "x-tenant": org,
        "x-csrf-token": csrf,
        "content-type": "application/pdf",
        "idempotency-key": randomUUID(),
      },
      body: payload,
    }),
    { params: Promise.resolve({ token: capToken }) },
  )
  expect(okUpload.status).toBe(200)
  expect(okUpload.headers.get("cache-control")).toContain("no-store")
  expect((await okUpload.json()).data.sizeBytes).toBe(payload.byteLength)

  const okDownload = await storageDownload(
    new NextRequest(base + "/api/storage/download/" + capToken, { headers: { host, cookie } }),
    { params: Promise.resolve({ token: capToken }) },
  )
  expect(okDownload.status).toBe(200)
  expect(okDownload.headers.get("content-type")).toBe("application/pdf")
  expect(okDownload.headers.get("cache-control")).toContain("no-store")
  expect(okDownload.headers.get("x-content-type-options")).toBe("nosniff")
  expect(okDownload.headers.get("content-security-policy")).toContain("sandbox")

  const unsafeHtml = await storageDownload(
    new NextRequest(base + "/api/storage/download/" + htmlToken, { headers: { host, cookie } }),
    { params: Promise.resolve({ token: htmlToken }) },
  )
  expect(unsafeHtml.status).toBe(200)
  expect(unsafeHtml.headers.get("content-type")).toBe("application/octet-stream")
})

it("proxies tenant-scoped SSE via /api/events without leaking tokens and clears revoked sessions", async () => {
  const { cookie, host } = await signInWithTenant()
  expect((await eventsGet(new NextRequest(base + "/api/events", { headers: { host } }))).status).toBe(401)

  const stream = await eventsGet(
    new NextRequest(base + "/api/events", {
      headers: { host, cookie, "last-event-id": "evt-0" },
    }),
  )
  expect(stream.status).toBe(200)
  expect(stream.headers.get("content-type")).toContain("text/event-stream")
  expect(stream.headers.get("cache-control")).toContain("no-store")
  const text = await stream.text()
  expect(text).toContain("document.scan.passed.v1")
  expect(text).not.toContain(access)
  expect(calls.at(-1)?.headers.lastEventId).toBe("evt-0")

  revokedEvents = true
  try {
    const expired = await eventsGet(new NextRequest(base + "/api/events", { headers: { host, cookie } }))
    expect(expired.status).toBe(401)
    expect(expired.headers.get("set-cookie")).toContain("Max-Age=0")
  } finally {
    revokedEvents = false
  }
})

it("validates upload file types and service navigation permissions", () => {
  expect(resolveContentType({ name: "quote.pdf", type: "application/pdf" })).toBe("application/pdf")
  expect(resolveContentType({ name: "list.xlsx", type: "" })).toBe(
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  )
  expect(resolveContentType({ name: "rows.csv", type: "text/csv" })).toBe("text/csv")
  expect(resolveContentType({ name: "scan.JPG", type: "image/jpeg" })).toBe("image/jpeg")
  expect(resolveContentType({ name: "macro.xlsm", type: "" })).toBeNull()
  expect(resolveContentType({ name: "payload.exe", type: "application/octet-stream" })).toBeNull()

  expect(servicePage("documents", ["document.read"])).toBe(true)
  expect(servicePage("documents", ["catalog.read"])).toBe(false)
  expect(servicePage("operations/jobs", ["job.inspect"])).toBe(true)
  expect(servicePage("operations/jobs", ["document.read"])).toBe(false)
})

it("renders connected Documents and Operations Jobs screens with RBAC gating and tenant-scoped caches", () => {
  function renderScreen(component: "documents" | "operations", path: string, permissions: string[], document = rejectedDoc) {
    const queryClient = new QueryClient()
    const tenantId = org
    const detail: DocumentDetail = {
      document,
      pages: [],
      scanResults: [
        {
          id: randomUUID(),
          documentId: rejectedDoc.id,
          jobId,
          verdict: "REJECTED",
          detectedMime: "application/pdf",
          serverSha256: "a".repeat(64),
          sizeBytes: 18452,
          pageCount: 2,
          reasonCodes: ["PDF_ACTIVE_CONTENT"],
          scannerVersion: "sandbox-1.0.0",
          createdAt: "2026-12-13T10:01:30Z",
        },
      ],
      jobs: [sampleJob],
    }
    const jobDetail: JobDetail = {
      job: sampleJob,
      attempts: [
        {
          id: randomUUID(),
          jobId,
          attemptNo: 2,
          fenceToken: 3,
          workerId: "worker-scan-01",
          outcome: "LEASE_EXPIRED",
          errorCode: "STALE_FENCE",
          errorMessage: "Worker lease expired before commit",
          startedAt: "2026-12-13T10:01:30Z",
          finishedAt: "2026-12-13T10:03:00Z",
        },
      ],
    }
    queryClient.setQueryData(tenantQueryKey(tenantId, "master", "documents?limit=25"), {
      data: [sampleDoc, rejectedDoc],
      meta: { request_id: "r1", version: 2 },
    })
    queryClient.setQueryData(tenantQueryKey(tenantId, "master", "documents/" + document.id), {
      data: detail,
      meta: { request_id: "r2", version: 3 },
    })
    queryClient.setQueryData(tenantQueryKey(tenantId, "master", "jobs?limit=25"), {
      data: [sampleJob],
      meta: { request_id: "r3", version: 4 },
    })
    queryClient.setQueryData(tenantQueryKey(tenantId, "master", "jobs/" + jobId), {
      data: jobDetail,
      meta: { request_id: "r4", version: 4 },
    })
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
      money: String,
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
        createElement(AppContext.Provider, { value: app }, createElement(component === "documents" ? Documents : Operations)),
      ),
    )
  }

  expect(renderScreen("documents", "/documents", [])).toContain("Access restricted")
  const docsReadOnly = renderScreen("documents", "/documents", ["document.read"])
  expect(docsReadOnly).toContain("supplier-quote-2026.pdf")
  expect(docsReadOnly).toContain("malicious-macro.pdf")
  expect(docsReadOnly).not.toContain("Upload documents")
  expect(renderScreen("documents", "/documents", ["document.read", "document.upload"])).toContain("Upload documents")

  const docDetailHtml = renderScreen("documents", "/documents/" + rejectedDoc.id, ["document.read"])
  expect(docDetailHtml).toContain("PDF_ACTIVE_CONTENT")
  expect(docDetailHtml).toContain("sandbox-1.0.0")
  expect(docDetailHtml).not.toContain("Download original")

  for (const status of ["PROCESSING", "QUEUED_FOR_MATCH"]) {
    const html = renderScreen("documents", "/documents/" + sampleDoc.id, ["document.read"], { ...sampleDoc, status })
    expect(html).toContain('data-state="active"><strong>3. Queue &amp; parse</strong><span>In progress</span>')
  }

  expect(renderScreen("operations", "/operations/jobs", ["document.read"])).toContain("Access restricted")
  const jobsInspect = renderScreen("operations", "/operations/jobs", ["job.inspect"])
  expect(jobsInspect).toContain("DOCUMENT_SCAN")
  expect(jobsInspect).toContain("2 / 4")
  expect(jobsInspect).toContain("#3")
  const jobDetailReadOnly = renderScreen("operations", "/operations/jobs/" + jobId, ["job.inspect"])
  expect(jobDetailReadOnly).toContain("worker-scan-01")
  expect(jobDetailReadOnly).toContain("STALE_FENCE")
  expect(jobDetailReadOnly).not.toContain("Retry job")
  const jobDetailAdmin = renderScreen("operations", "/operations/jobs/" + jobId, ["job.inspect", "job.retry"])
  expect(jobDetailAdmin).toContain("Retry job")
  expect(jobDetailAdmin).toContain("/operations/jobs?job=" + jobId)
})
