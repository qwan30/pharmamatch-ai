import { randomBytes } from "node:crypto"
import type { NextRequest } from "next/server"
import { z } from "zod"
import { check } from "@/lib/permissions"
import { failure, json } from "@/server/transport"
import { settings } from "@/server/identity/config"
import { requestCore } from "@/server/identity/core"
import { lookup, refresh } from "@/server/identity/session"

export const dynamic = "force-dynamic"

const TOKEN_PATTERN = /^[A-Za-z0-9._~-]{16,2048}$/
const SAFE_DOWNLOAD_TYPES = new Set([
  "application/pdf",
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  "text/csv",
  "image/png",
  "image/jpeg",
  "application/octet-stream",
])
const problem = z.object({
  code: z.string().regex(/^[A-Z0-9_]{1,100}$/),
})

function safeDisposition(raw: string | null) {
  const match = raw?.match(/filename="?([A-Za-z0-9._ -]{1,180})"?/i)
  const clean = match?.[1]?.replaceAll('"', "").trim()
  return clean ? `attachment; filename="${clean}"` : "attachment"
}

async function handle(req: NextRequest, context: { params: Promise<{ token: string }> }) {
  const cfg = settings(req)
  const login = lookup(req, cfg)
  check(login, "SESSION", 401)
  check(login.tenant, "FORBIDDEN", 403)
  const tenant = login.tenant
  const headerTenant = req.headers.get("x-tenant")
  if (headerTenant !== null) check(headerTenant === login.tenant, "FORBIDDEN", 403)

  const { token } = await context.params
  check(TOKEN_PATTERN.test(token), "INVALID", 400)

  const report = req.nextUrl.searchParams.get("kind") === "report"
  if (report) {
    await refresh(cfg, login)
    check(lookup(req, cfg) === login && login.tenant === tenant, "FORBIDDEN", 403)
  }
  const response = report ? await requestCore(cfg, login, "reports/download/" + encodeURIComponent(token), tenant) :
    await fetch(cfg.api + "/api/v1/documents/download/" + encodeURIComponent(token), {
    method: "GET",
    headers: {
      "x-request-id": cfg.requestId,
      traceparent: "00-" + cfg.traceId + "-" + randomBytes(8).toString("hex") + "-01",
    },
    redirect: "error",
    cache: "no-store",
    signal: AbortSignal.timeout(30000),
  })
  if (report && (lookup(req, cfg) !== login || login.tenant !== tenant)) {
    await response.body?.cancel()
    check(false, "FORBIDDEN", 403)
  }
  if (!response.ok) {
    const raw: unknown = await response.json().catch(() => null)
    const err = problem.safeParse(raw)
    return json(err.success ? err.data : { code: "UNAVAILABLE" }, response.status)
  }

  const upstreamType = (response.headers.get("content-type") ?? "application/octet-stream")
    .split(";")[0]
    ?.trim()
    .toLowerCase()
  const contentType = SAFE_DOWNLOAD_TYPES.has(upstreamType) ? upstreamType : "application/octet-stream"

  return new Response(response.body, {
    status: 200,
    headers: {
      "Content-Type": contentType,
      "Content-Disposition": safeDisposition(response.headers.get("content-disposition")),
      "Cache-Control": "private, no-store",
      Vary: "Cookie",
      "X-Content-Type-Options": "nosniff",
      "Content-Security-Policy": "sandbox",
    },
  })
}

export async function GET(req: NextRequest, context: { params: Promise<{ token: string }> }) {
  return handle(req, context).catch(failure)
}
