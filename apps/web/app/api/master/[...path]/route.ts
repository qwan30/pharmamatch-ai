import type { NextRequest } from "next/server"
import { z } from "zod"
import { traceLookup } from "@/lib/trace-lookup"
import { check, DomainError } from "@/lib/permissions"
import { failure, json, readJsonText } from "@/server/transport"
import { settings } from "@/server/identity/config"
import { profileForTenant, requestCore } from "@/server/identity/core"
import { clearCookie, invalidate, lookup, refresh } from "@/server/identity/session"

const lists = [
  "portal-deliveries",
  "catalog/skus",
  "catalog/ingredients",
  "catalog/manufacturers",
  "catalog/aliases",
  "suppliers",
  "suppliers/:id/mappings",
  "offers",
  "purchase-requests",
  "purchase-orders",
  "goods-receipts",
  "inventory/adjustments",
  "inventory/returns",
  "invoices",
]
const details = ["catalog/skus/:id", "suppliers/:id", "offers/:id", "purchase-orders/:id"]
const transitions = [
  "delivery-reviews/:id/decide",
  "portal-deliveries/:id/retry",
  "invoices/:id/pilot",
  "catalog/skus/:id/archive",
  "catalog/aliases/:id/approve",
  "catalog/aliases/:id/revoke",
  "catalog/imports/:id/finalize",
  "catalog/imports/:id/commit",
  "suppliers/:id/mappings/:id/verify",
  "documents/:id/finalize",
  "documents/:id/cancel",
  "documents/:id/retry",
  "documents/:id/rematch",
  "documents/:id/apply",
  "review/tasks/:id/claim",
  "review/tasks/:id/release",
  "review/tasks/:id/correct",
  "review/tasks/:id/decide",
  "purchase-requests/:id/sourcing/commit",
  "purchase-requests/:id/cancel",
  "purchase-orders/:id/submit",
  "purchase-orders/:id/approve",
  "purchase-orders/:id/reject",
  "purchase-orders/:id/revise",
  "purchase-orders/:id/dispatch",
  "purchase-orders/:id/cancel",
  "copilot/threads/:id/turns/:id/cancel",
  "copilot/proposals/:id/confirm",
  "copilot/proposals/:id/cancel",
  "purchase-orders/:id/close",
  "goods-receipts/:id/post",
  "goods-receipts/:id/cancel",
  "inventory/lots/:id/disposition",
  "inventory/adjustments/:id/approve",
  "inventory/adjustments/:id/reject",
  "inventory/returns/:id/approve",
  "inventory/returns/:id/reject",
  "invoices/:id/reconcile",
  "invoices/:id/issues/:id/resolve",
  "invoices/:id/accept",
  "invoices/:id/reject",
  "jobs/:id/retry",
  "jobs/:id/cancel",
]
const reads = [
  "delivery-reviews",
  "invoices/:id/pilot",
  ...lists,
  ...details,
  "catalog/search",
  "catalog/index/status",
  "catalog/imports/:id",
  "catalog/exports/:id",
  "catalog/skus/:id/revisions",
  "catalog/skus/:id/revisions/:revision",
  "documents",
  "documents/:id",
  "documents/:id/preview-url",
  "documents/:id/extracted",
  "documents/:id/matches",
  "documents/:id/pages/:revision/image-url",
  "review/tasks",
  "review/tasks/:id",
  "purchase-requests/:id",
  "purchase-orders/:id/revisions",
  "approvals",
  "goods-receipts/:id",
  "inventory/stock",
  "inventory/lots",
  "inventory/movements",
  "invoices/:id",
  "jobs",
  "jobs/:id",
  "eval-runs",
  "eval-runs/:id",
  "ai/usage",
  "ai/trace",
  "dashboard",
  "reports/procurement",
  "reports/impact",
  "reports/ai-quality",
  "audit-events",
  "warehouses",
  "exports",
  "exports/:id",
  "exports/:id/download-url",
  "copilot/threads",
  "copilot/threads/:id",
  "copilot/proposals/:id",
]
const creates = [
  "reports/impact",
  ...lists,
  "catalog/imports",
  "catalog/exports",
  "exports",
  "catalog/index/rebuild",
  "offers/compare",
  "documents/upload-url",
  "purchase-requests/:id/sourcing/preview",
  "copilot/threads",
  "copilot/threads/:id/messages",
  "copilot/threads/:id/research-messages",
]
const filters: Record<string, string[]> = {
  "audit-events": ["q", "action"],
  "reports/procurement": ["startDate", "endDate", "warehouseId", "supplierId", "status"],
  "reports/impact": ["startDate", "endDate"],
  "reports/ai-quality": ["startDate", "endDate"],
  "catalog/aliases": ["skuId"],
  offers: ["skuId", "supplierId"],
  documents: ["status", "declaredType", "supplierId", "q"],
  "review/tasks": ["status", "documentId", "assignedToMe", "q"],
  "purchase-requests": ["status", "warehouseId", "q"],
  "purchase-orders": ["status", "supplierId", "warehouseId", "requestId", "q"],
  approvals: ["status"],
  "goods-receipts": ["purchaseOrderId", "warehouseId", "status"],
  "inventory/stock": ["warehouseId", "skuId", "q"],
  "inventory/lots": ["warehouseId", "skuId", "disposition", "nearExpiryDays"],
  "inventory/movements": ["warehouseId", "skuId", "lotId"],
  "inventory/adjustments": ["warehouseId", "status"],
  "inventory/returns": ["purchaseOrderId", "status"],
  invoices: ["supplierId", "purchaseOrderId", "status"],
  jobs: ["state", "stage", "entityId"],
  "ai/usage": ["day", "stage"],
  "catalog/skus": [
    "q",
    "brand",
    "ingredient",
    "strength",
    "form",
    "manufacturer",
    "pack",
    "status",
    "quality",
  ],
}
const problem = z.object({
  code: z.string().regex(/^[A-Z0-9_]{1,100}$/),
  current_version: z.int().positive().optional(),
  errors: z.array(z.object({ field: z.string().max(120), code: z.string().max(100) })).optional(),
})
const envelope = z.object({
  data: z.union([z.record(z.string(), z.unknown()), z.array(z.record(z.string(), z.unknown()))]),
  meta: z.object({
    request_id: z.string(),
    version: z.int(),
    has_more: z.boolean().optional(),
    next_cursor: z.string().nullable().optional(),
  }),
})

async function handle(req: NextRequest) {
  const cfg = settings(req)
  const login = lookup(req, cfg)
  check(login, "SESSION", 401)
  check(login.tenant && login.tenant === req.headers.get("x-tenant"), "FORBIDDEN", 403)
  const path = req.nextUrl.pathname.slice("/api/master/".length)
  const route = path
    .split("/")
    .map((part) => {
      if (z.uuid().safeParse(part).success) return ":id"
      if (/^[1-9]\d{0,8}$/.test(part)) return ":revision"
      check(/^[a-z]+(?:-[a-z]+)*$/.test(part), "NOT_FOUND", 404)
      return part
    })
    .join("/")
  const { method } = req
  let write
  if (method === "GET") {
    check(reads.includes(route), "NOT_FOUND", 404)
    const extra = filters[route === "catalog/search" ? "catalog/skus" : route] ?? []
    const allowed = route === "ai/trace" ? ["id", "kind"] : ["limit", "cursor", ...extra]
    if (route === "ai/trace") {
      check(traceLookup.safeParse(Object.fromEntries(req.nextUrl.searchParams)).success, "INVALID", 400)
    }
    for (const [name, value] of req.nextUrl.searchParams) {
      check(
        allowed.includes(name) &&
          value.length <= 1024 &&
          req.nextUrl.searchParams.getAll(name).length === 1,
        "INVALID",
        400,
      )
    }
  } else {
    check(method === "PATCH" || method === "POST" || method === "DELETE", "NOT_FOUND", 404)
    check(
      method === "PATCH" ? details.includes(route) :
        method === "DELETE" ? route === "copilot/threads/:id" :
          creates.includes(route) || transitions.includes(route),
      "NOT_FOUND",
      404,
    )
    check(
      req.headers.get("origin") === cfg.origin && login.csrf === req.headers.get("x-csrf-token"),
      "FORBIDDEN",
      403,
    )
    const key = req.headers.get("idempotency-key")
    check(key && /^[a-zA-Z0-9._:-]{1,128}$/.test(key), "PRECONDITION", 428)
    const match = req.headers.get("if-match")
    let version
    if (method === "PATCH" || method === "DELETE" || transitions.includes(route)) {
      check(match && /^"[1-9]\d*"$/.test(match), "PRECONDITION", 428)
      version = z
        .int()
        .positive()
        .parse(Number(match.slice(1, -1)))
    } else check(!match, "INVALID", 400)
    check(!req.nextUrl.search, "INVALID", 400)
    const limit = route === "catalog/imports" || route === "portal-deliveries" ? 3 * 1024 * 1024 : 256 * 1024
    const body = await readJsonText(req, limit)
    z.record(z.string(), z.unknown()).parse(JSON.parse(body))
    write = { method, body, key, version } as const
  }
  try {
    await refresh(cfg, login)
    check(lookup(req, cfg) === login, "SESSION", 401)
    const response = await requestCore(cfg, login, path + req.nextUrl.search, login.tenant, write)
    if (response.status === 401) throw new DomainError("SESSION", 401)
    if (response.status === 403) await profileForTenant(cfg, login)
    check(lookup(req, cfg) === login, "SESSION", 401)
    const raw: unknown = await response.json().catch(() => {
      throw new DomainError("UNAVAILABLE", 503)
    })
    if (!response.ok) {
      const error = problem.safeParse(raw)
      return json(error.success ? error.data : { code: "UNAVAILABLE" }, response.status)
    }
    const value = envelope.safeParse(raw)
    check(value.success, "UNAVAILABLE", 503)
    const result = json(value.data, response.status)
    const etag = response.headers.get("etag")
    if (etag) result.headers.set("etag", etag)
    return result
  } catch (error) {
    if (error instanceof DomainError && error.code === "SESSION") {
      const expired = failure(new DomainError("SESSION", 401))
      if (lookup(req, cfg) !== login) return expired
      invalidate(req, cfg)
      return clearCookie(expired, cfg)
    }
    throw error
  }
}
async function master(req: NextRequest) {
  return handle(req).catch(failure)
}
export { master as GET, master as POST, master as PATCH, master as DELETE }
