import { randomBytes } from "node:crypto"
import type { NextRequest } from "next/server"
import { z } from "zod"
import { check, DomainError } from "@/lib/permissions"
import { failure, json } from "@/server/transport"
import { settings } from "@/server/identity/config"
import { lookup } from "@/server/identity/session"

export const dynamic = "force-dynamic"

const MAX_UPLOAD_BYTES = 25 * 1024 * 1024
const TOKEN_PATTERN = /^[A-Za-z0-9._~-]{16,2048}$/
const ALLOWED_UPLOAD_TYPES = new Set([
  "application/pdf",
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  "text/csv",
  "image/png",
  "image/jpeg",
  "application/octet-stream",
])
const problem = z.object({
  code: z.string().regex(/^[A-Z0-9_]{1,100}$/),
  current_version: z.int().positive().optional(),
})
const receiptEnvelope = z.object({
  data: z.record(z.string(), z.unknown()),
  meta: z.object({
    request_id: z.string(),
    version: z.int(),
  }),
})

async function handle(req: NextRequest, context: { params: Promise<{ token: string }> }) {
  const cfg = settings(req)
  const login = lookup(req, cfg)
  check(login, "SESSION", 401)
  check(login.tenant && login.tenant === req.headers.get("x-tenant"), "FORBIDDEN", 403)
  check(
    req.headers.get("origin") === cfg.origin && login.csrf === req.headers.get("x-csrf-token"),
    "FORBIDDEN",
    403,
  )
  const { token } = await context.params
  check(TOKEN_PATTERN.test(token), "INVALID", 400)

  const declaredLen = req.headers.get("content-length")
  if (declaredLen !== null) {
    const parsedLen = Number(declaredLen)
    check(Number.isFinite(parsedLen) && parsedLen > 0, "INVALID", 400)
    check(parsedLen <= MAX_UPLOAD_BYTES, "TOO_LARGE", 413)
  }

  const rawType = (req.headers.get("content-type") ?? "application/octet-stream").split(";")[0]?.trim().toLowerCase()
  const contentType = ALLOWED_UPLOAD_TYPES.has(rawType) ? rawType : "application/octet-stream"

  const idempotencyKey = req.headers.get("idempotency-key")
  if (idempotencyKey) check(/^[a-zA-Z0-9._:-]{1,128}$/.test(idempotencyKey), "INVALID", 400)

  const reader = req.body?.getReader()
  check(reader, "INVALID", 400)
  const chunks: Uint8Array[] = []
  let total = 0
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    total += value.byteLength
    if (total > MAX_UPLOAD_BYTES) {
      await reader.cancel()
      throw new DomainError("TOO_LARGE", 413)
    }
    chunks.push(value)
  }
  check(total > 0, "INVALID", 400)
  const payload = Buffer.concat(chunks)

  const headers = new Headers({
    "content-type": contentType,
    "x-request-id": cfg.requestId,
    traceparent: "00-" + cfg.traceId + "-" + randomBytes(8).toString("hex") + "-01",
    accept: "application/json",
  })
  if (idempotencyKey) headers.set("idempotency-key", idempotencyKey)

  const response = await fetch(cfg.api + "/api/v1/documents/upload/" + encodeURIComponent(token), {
    method: "PUT",
    headers,
    body: payload,
    redirect: "error",
    cache: "no-store",
    signal: AbortSignal.timeout(60000),
  })
  const raw: unknown = await response.json().catch(() => {
    throw new DomainError("UNAVAILABLE", 503)
  })
  if (!response.ok) {
    const err = problem.safeParse(raw)
    return json(err.success ? err.data : { code: "UNAVAILABLE" }, response.status)
  }
  const parsed = receiptEnvelope.safeParse(raw)
  check(parsed.success, "UNAVAILABLE", 503)
  return json(parsed.data, response.status)
}

export async function PUT(req: NextRequest, context: { params: Promise<{ token: string }> }) {
  return handle(req, context).catch(failure)
}
