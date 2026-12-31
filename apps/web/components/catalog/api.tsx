"use client"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { useRef, useState, type ReactNode } from "react"
import { ChevronLeft, ChevronRight } from "lucide-react"
import type { Meta } from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { tenantQueryKey } from "@/lib/query/keys"
import { Button } from "@/components/ui"
import { reason } from "./reasons"

type Page<T> = { data: T; meta: Meta }
type Filters = Record<string, string>
type Change = {
  path: string
  body: object
  version?: number
  method?: "POST" | "PATCH" | "DELETE"
}
export class Problem extends Error {
  constructor(
    public status: number,
    code: string,
    public field?: string,
  ) {
    super(code)
  }
}
export async function send<T>(path: string, tenant: string, init: RequestInit): Promise<Page<T>> {
  const response = await fetch("/api/master/" + path, {
    ...init,
    headers: { "X-Tenant": tenant, ...init.headers },
    cache: "no-store",
    redirect: "error",
  })
  if (response.status === 401) location.reload()
  const value = await response.json()
  if (!response.ok) throw new Problem(response.status, value.code, value.errors?.[0]?.field)
  return value
}
function address(path: string, filters: Filters) {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) if (value.trim()) params.set(key, value.trim())
  return path + (params.size ? "?" + params : "")
}
export function useResource<T>(
  path: string,
  filters: Filters = {},
  enabled = true,
  refetchInterval: number | false | ((query: { state: { data: Page<T> | undefined } }) => number | false) = false,
) {
  const {
    session: { tenant },
  } = useApp()
  const url = address(path, filters)
  return useQuery({
    queryKey: tenantQueryKey(tenant, "master", url),
    queryFn: ({ signal }) => send<T>(url, tenant, { signal }),
    enabled,
    retry: false,
    refetchOnWindowFocus: false,
    refetchInterval,
  })
}
export function useDirectory<T>(path: string, filters: Filters = {}, enabled = true) {
  const {
    session: { tenant },
  } = useApp()
  return useQuery({
    queryKey: tenantQueryKey(tenant, "master", "directory", address(path, filters)),
    queryFn: async ({ signal }) => {
      const rows: T[] = []
      const seen = new Set<string>()
      let cursor = ""
      do {
        const page = await send<T[]>(address(path, { ...filters, cursor, limit: "100" }), tenant, { signal })
        rows.push(...page.data)
        if (!page.meta.has_more) break
        cursor = page.meta.next_cursor ?? ""
        if (!cursor || seen.has(cursor)) throw new Problem(503, "INVALID_CURSOR")
        seen.add(cursor)
      } while (cursor)
      return rows
    },
    enabled,
    retry: false,
    refetchOnWindowFocus: false,
  })
}
export function useList<T>(
  path: string,
  filters: Filters = {},
  refetchInterval: number | false | ((query: { state: { data: Page<T[]> | undefined } }) => number | false) = false,
) {
  const { t } = useApp()
  const [pages, set] = useState<string[]>([])
  const result = useResource<T[]>(
    path,
    {
      ...filters,
      cursor: pages.at(-1) ?? "",
      limit: "25",
    },
    true,
    refetchInterval,
  )
  const next = result.data?.meta.next_cursor
  const pager =
    pages.length > 0 || next ? (
      <div className="actions">
        <Button size="sm" variant="outline" disabled={!pages.length} onClick={() => set(pages.slice(0, -1))}>
          <ChevronLeft />
          {t("Previous", "Trước")}
        </Button>
        <span>
          {t("Page", "Trang")} {pages.length + 1}
        </span>
        <Button size="sm" variant="outline" disabled={!next} onClick={() => next && set([...pages, next])}>
          {t("Next", "Tiếp")}
          <ChevronRight />
        </Button>
      </div>
    ) : null
  return { ...result, rows: result.data?.data ?? [], pager }
}

export function Feedback({ error, retry }: { error: unknown; retry?: () => void }) {
  const { t } = useApp()
  const problem = error instanceof Problem ? error : undefined
  const code = problem?.message ?? "NETWORK"
  const status = problem?.status
  const messages: Record<number, string> = {
    400: t("Check the fields and try again.", "Kiểm tra các trường rồi thử lại."),
    403: t("You don't have access to this action.", "Bạn không có quyền thực hiện thao tác này."),
    404: t("Record not found in this organization.", "Không tìm thấy dữ liệu trong tổ chức này."),
    409: t("This change conflicts with an existing record.", "Thay đổi này xung đột với dữ liệu hiện có."),
    413: t("The file is too large.", "Tệp quá lớn."),
    415: t("Choose a CSV or XLSX file.", "Chọn tệp CSV hoặc XLSX."),
    422: t("Check the fields and try again.", "Kiểm tra các trường rồi thử lại."),
    429: t("Too many requests. Try again later.", "Quá nhiều yêu cầu. Vui lòng thử lại sau."),
  }
  const message =
    reason(code, t) ??
    messages[status ?? 0] ??
    t(
      "Could not complete the request. Check your connection and try again.",
      "Không thể hoàn tất yêu cầu. Kiểm tra kết nối rồi thử lại.",
    )
  return (
    <div role="alert" className="notice danger between">
      <span>
        {message}{" "}
        <small>
          {problem?.field} {code}
        </small>
      </span>
      {(retry || status === 409 || status === 403) && (
        <Button variant="outline" size="sm" onClick={retry ?? (() => location.reload())}>
          {retry ? t("Retry", "Thử lại") : t("Reload", "Tải lại")}
        </Button>
      )}
    </div>
  )
}

type ReadState = { isLoading: boolean; error: unknown; refetch: () => unknown }
export function Results({ query, children }: { query: ReadState; children: ReactNode }) {
  const { t } = useApp()
  if (query.error) return <Feedback error={query.error} retry={() => void query.refetch()} />
  if (query.isLoading)
    return (
      <div role="status" className="frame stack">
        <div className="panel muted">{t("Loading records…", "Đang tải dữ liệu…")}</div>
      </div>
    )
  return children
}

export function useSave() {
  const {
    session: { tenant, csrf },
  } = useApp()
  const client = useQueryClient()
  const [error, setError] = useState<unknown>()
  const [pending, setPending] = useState(false)
  const busy = useRef(false)
  const retry = useRef<{ signature: string; key: string } | undefined>(undefined)
  async function save<T>({ path, body, method = "POST", version }: Change) {
    if (busy.current) return
    const signature = JSON.stringify([tenant, path, method, body, version])
    const key = retry.current?.signature === signature ? retry.current.key : crypto.randomUUID()
    busy.current = true
    retry.current = { signature, key }
    setPending(true)
    setError(undefined)
    try {
      const result = await send<T>(path, tenant, {
        method,
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": csrf,
          "Idempotency-Key": key,
          ...(version ? { "If-Match": '"' + version + '"' } : {}),
        },
        body: JSON.stringify(body),
      })
      retry.current = undefined
      if (
        path !== "offers/compare" &&
        path !== "catalog/exports" &&
        !path.endsWith("/sourcing/preview")
      ) {
        const resource = path
          .split("/")
          .slice(0, path.startsWith("catalog/") ? 2 : 1)
          .join("/")
        await client.invalidateQueries({
          queryKey: tenantQueryKey(tenant, "master"),
          predicate: ({ queryKey }) => {
            const url = String(queryKey.at(-1))
            if (path.startsWith("copilot/threads/") && path.endsWith("/messages"))
              return url.split("?")[0] === path.slice(0, -"/messages".length)
            if (path.startsWith("copilot/proposals/"))
              return url.split("?")[0] === path.slice(0, path.lastIndexOf("/")) || url.startsWith("purchase-orders")
            if (path.includes("/mappings")) return url.startsWith(path.split("/mappings")[0] + "/mappings")
            if (resource === "catalog/skus")
              return (
                url.startsWith(resource) ||
                url.startsWith("catalog/search") ||
                url.startsWith("catalog/aliases")
              )
            if (
              path.startsWith("purchase-requests") ||
              path.startsWith("purchase-orders") ||
              path.startsWith("approvals") ||
              path.startsWith("goods-receipts") ||
              path.startsWith("inventory/") ||
              path.startsWith("invoices")
            )
              return (
                url.startsWith("purchase-requests") ||
                url.startsWith("purchase-orders") ||
                url.startsWith("approvals") ||
                url.startsWith("goods-receipts") ||
                url.startsWith("inventory/") ||
                url.startsWith("invoices")
              )
            if (url.startsWith("ai/trace?"))
              return ["jobs", "documents", "review", "catalog/index"].includes(resource)
            if (resource === "delivery-reviews") return url.startsWith("delivery-reviews") || url.startsWith("documents")
            if (path.startsWith("review/") || path.endsWith("/apply"))
              return (
                url.startsWith("review/") ||
                url.startsWith("documents") ||
                url.startsWith("jobs") ||
                url.startsWith("offers") ||
                url.startsWith("purchase-requests") ||
                url.startsWith("invoices")
              )
            if (path === "catalog/index/rebuild")
              return url.startsWith("catalog/index") || url.startsWith("jobs")
            if (resource === "documents" || resource === "jobs")
              return url.startsWith("documents") || url.startsWith("jobs")
            return url.startsWith(resource)
          },
        })
      }
      return result.data
    } catch (err) {
      if (err instanceof Problem && err.status < 500) retry.current = undefined
      setError(err)
    } finally {
      busy.current = false
      setPending(false)
    }
  }
  return { save, pending, failedStatus: error instanceof Problem ? error.status : undefined, feedback: error ? <Feedback error={error} /> : null }
}
