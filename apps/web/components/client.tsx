"use client"
import { tenantQueryKey } from "@/lib/query/keys"
import { formatVnd } from "@/lib/design/money"
import { useEffect, useRef, useState } from "react"
import dynamic from "next/dynamic"
import Link from "next/link"
import { usePathname, useRouter, useSearchParams } from "next/navigation"
import { QueryClient, QueryClientProvider, skipToken, useQuery, useQueryClient } from "@tanstack/react-query"
import { X } from "lucide-react"
import { AppContext, type Translate } from "@/lib/app"
import type { Session, Workspace, Member, Result } from "@/lib/model"
import { hasRole } from "@/lib/permissions"
import { allowed } from "@/lib/navigation"
import { roles } from "@/lib/labels"
import { Foundation } from "@/features/settings/foundation"
import { CreateOrganization } from "./organization"
import { Shell } from "./shell"
import { Brand, entries } from "./nav"
import { Badge, Button, Empty } from "./ui"
import Approvals from "@/features/approvals"

const Records = dynamic(() => import("@/features/records"))
const Catalog = dynamic(() => import("./catalog"))
const Documents = dynamic(() => import("./documents"))
const Review = dynamic(() => import("./review"))
const Procurement = dynamic(() => import("./procurement"))
const Copilot = dynamic(() => import("./copilot"))
const Fulfillment = dynamic(() => import("./fulfillment"))
const Operations = dynamic(() => import("./operations"))
const Reporting = dynamic(() => import("./reporting"))
const Purchasing = dynamic(() => import("@/features/purchasing"))
const Insights = dynamic(() => import("@/features/insights"))
const Settings = dynamic(() => import("@/features/settings"))
const Showcase = dynamic(() => import("./showcase"))
type Local = {
  session: Omit<Session, "actor"> & { actor: Member | null }
  data: Workspace | null
  result?: Result
}
type Toast = { message: string; error?: boolean; stale?: boolean }
const channelName = "pm-session"
function Content({ path }: { path: string }) {
  const key = path.split("/")[1] ?? ""
  if (key === "approvals") return <Approvals />
  if (["review", "documents", "catalog", "suppliers", "offers"].includes(key)) return <Records />
  if (["purchase-orders", "purchase-requests", "receipts", "invoices", "inventory"].includes(key))
    return <Purchasing />
  if (key === "settings") return <Settings />
  if (key === "showcase" && process.env.NODE_ENV === "development") return <Showcase />
  return <Insights />
}
function Provider() {
  const router = useRouter()
  const current = usePathname()
  const params = useSearchParams()
  const path = current === "/" ? "/approvals" : current
  const login = path === "/login" || path === "/invite"
  const queryClient = useQueryClient()
  const [lang, setLang] = useState<"en" | "vi" | undefined>()
  const [switching, hide] = useState(false)
  const [pending, busy] = useState(false)
  const lock = useRef(false)
  const messages = useRef<BroadcastChannel | null>(null)
  const [toast, show] = useState<Toast | null>(null)
  const retry = useRef<{ body: string; key: string; version: number } | null>(null)
  const [activeTenantId, selectTenant] = useState("")
  const [unavailable, setUnavailable] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    async function bootstrap() {
      const r = await fetch("/api/workspace" + (login ? "?login=1" : ""), { cache: "no-store", signal })
      if (!r.ok) throw new Error("WORKSPACE")
      const result = (await r.json()) as Local
      if (signal.aborted) return
      const tenant = result.session.tenant
      queryClient.setQueryData(tenantQueryKey(tenant, "workspace"), result.data)
      queryClient.setQueryData(tenantQueryKey(tenant, "session"), result.session)
      selectTenant(tenant)
    }
    void bootstrap().catch(() => {
      if (!signal.aborted) setUnavailable(true)
    })
    return () => controller.abort()
  }, [login, queryClient])
  const { data: session } = useQuery<Local["session"]>({
    queryKey: tenantQueryKey(activeTenantId, "session"),
    queryFn: skipToken,
    staleTime: Infinity,
  })
  const keyForWorkspace = tenantQueryKey(activeTenantId, "workspace")
  const { data: w } = useQuery<Local["data"]>({
    queryKey: tenantQueryKey(activeTenantId, "workspace"),
    enabled: false,
    queryFn: skipToken,
    staleTime: Infinity,
  })
  const actor = session?.actor
  const locale = lang ?? w?.preferences?.locale ?? "vi"
  const t: Translate = (en, vi) => (locale === "vi" ? vi : en)
  function setLocale(l: "en" | "vi") {
    setLang(l)
    localStorage.setItem("pm-language", l)
  }
  const title = entries.find(([key]) => path === "/" + key || path.startsWith("/" + key + "/"))
  const pageTitle = title ? t(title[1], title[2]) : t("Workspace", "Không gian làm việc")
  useEffect(() => {
    document.documentElement.lang = locale
    document.title = pageTitle + " · PharmaMatch AI"
  }, [pageTitle, locale])
  useEffect(() => {
    if (!toast || toast.error) return
    const timer = setTimeout(() => show(null), 4000)
    return () => clearTimeout(timer)
  }, [toast])
  useEffect(() => {
    const saved = localStorage.getItem("pm-language")
    if (saved === "en" || saved === "vi") queueMicrotask(() => setLang(saved))
    const channel = new BroadcastChannel(channelName)
    messages.current = channel
    const reload = () => {
      hide(true)
      queryClient.clear()
      location.reload()
    }
    const restore = (ev: PageTransitionEvent) => {
      if (ev.persisted) reload()
    }
    channel.onmessage = reload
    window.addEventListener("pageshow", restore)
    return () => {
      channel.close()
      window.removeEventListener("pageshow", restore)
    }
  }, [queryClient])
  useEffect(() => {
    if (!session?.demo || !actor || !w || switching) return
    const events = new EventSource("/api/events")
    events.onmessage = (e) => {
      const value = JSON.parse(e.data)
      if (lock.current) return
      if (!value || value.actor !== actor.id || value.tenant !== w.id) {
        events.close()
        hide(true)
        location.reload()
      } else if (value.version > w.version) {
        show({
          message:
            locale === "en"
              ? "New changes are available. Reload before saving."
              : "Dữ liệu đã thay đổi. Tải lại trước khi lưu.",
          error: true,
          stale: true,
        })
      }
    }
    return () => events.close()
  }, [actor, session, w, locale, switching])
  useEffect(() => {
    if (!session || session.demo || !actor || !activeTenantId || switching) return
    const events = new EventSource("/api/events")
    const handleEvent = (raw: string) => {
      try {
        const parsed = JSON.parse(raw) as { tenant_id?: string; event_type?: string }
        if (parsed.tenant_id && parsed.tenant_id !== activeTenantId) return
        void queryClient.invalidateQueries({
          queryKey: tenantQueryKey(activeTenantId, "master"),
          predicate: ({ queryKey }) => {
            const url = String(queryKey.at(-1))
            return (
              url.startsWith("documents") ||
              url.startsWith("review/") ||
              url.startsWith("purchase-requests") ||
              url.startsWith("purchase-orders") ||
              url.startsWith("approvals") ||
              url.startsWith("goods-receipts") ||
              url.startsWith("inventory/") ||
              url.startsWith("invoices") ||
              url.startsWith("jobs") ||
              url.startsWith("offers") ||
              url.startsWith("ai/usage") ||
              url.startsWith("catalog/index")
            )
          },
        })
      } catch {
        return
      }
    }
    const listener = (e: MessageEvent) => handleEvent(String(e.data ?? ""))
    events.onmessage = listener
    for (const type of [
      "document.upload.finalized.v1",
      "document.scan.passed.v1",
      "document.scan.rejected.v1",
      "document.extraction.completed.v1",
      "document.extraction.failed.v1",
      "document.match.completed.v1",
      "catalog.index.promoted.v1",
      "review.task.decided.v1",
      "document.applied.v1",
      "purchase_order.submitted.v1",
      "purchase_order.approved.v1",
      "purchase_order.dispatched.v1",
      "purchase_order.closed.v1",
      "goods_receipt.posted.v1",
      "inventory.adjustment_approved.v1",
      "supplier_invoice.reconciled.v1",
      "job.dead_lettered.v1",
    ]) {
      events.addEventListener(type, listener)
    }
    return () => events.close()
  }, [actor, session, activeTenantId, switching, queryClient])
  const flash = toast && (
    <div role={toast.error ? "alert" : "status"} className="toast">
      {toast.message}
      {toast.stale && <button onClick={() => location.reload()}>{t("Reload", "Tải lại")}</button>}
      <button aria-label={t("Dismiss", "Đóng")} onClick={() => show(null)}>
        <X size={16} />
      </button>
    </div>
  )
  async function act(action: string, payload: unknown): Promise<Result | null> {
    if (!session || lock.current) return null
    const context = ["select", "login", "logout", "join", "organization.create"].includes(action)
    if (context) hide(true)
    lock.current = true
    busy(true)
    show(null)
    const body = JSON.stringify({ action, payload })
    const version = w?.version ?? 0
    const key =
      retry.current?.body === body && retry.current.version === version
        ? retry.current.key
        : crypto.randomUUID()
    try {
      const r = await fetch("/api/workspace", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": session.csrf,
          "Idempotency-Key": key,
          "If-Match": String(version),
          "X-Tenant": session.tenant,
        },
        body,
      })
      const value = await r.json()
      retry.current = null
      if (!r.ok) {
        if (r.status === 401 || (!session.demo && r.status === 403)) {
          hide(true)
          await queryClient.cancelQueries()
          queryClient.clear()
          messages.current?.postMessage("changed")
          location.reload()
          return null
        }
        show({
          message: value.detail?.[locale === "en" ? 0 : 1] ?? t("Unable to save.", "Không thể lưu."),
          error: true,
          stale: value.code === "STALE",
        })
        hide(false)
        return null
      }
      const { result, ...response } = value as Local
      if (context) {
        await queryClient.cancelQueries()
        queryClient.clear()
        messages.current?.postMessage("changed")
        location.replace(
          action === "logout"
            ? "/login"
            : !session.demo
              ? "/settings"
              : action === "login" && response.session.orgs.length > 1
                ? "/select-organization"
                : "/dashboard",
        )
      } else if (!result?.preview && response.session) {
        if (response.session.tenant !== session.tenant) {
          queryClient.clear()
          location.reload()
          return null
        }
        queryClient.setQueryData(keyForWorkspace, response.data)
        queryClient.setQueryData(tenantQueryKey(activeTenantId, "session"), response.session)
      }
      return result ?? {}
    } catch {
      retry.current = { body, key, version }
      show({
        message: t("Connection lost. Retry with the same details.", "Mất kết nối. Thử lại với cùng dữ liệu."),
        error: true,
      })
      hide(false)
      return null
    } finally {
      busy(false)
      lock.current = false
    }
  }
  if (unavailable)
    return (
      <main className="load-page">
        <div className="panel stack auth-box">
          <Brand />
          <h1>{t("Workspace unavailable", "Không thể kết nối")}</h1>
          <p>
            {t(
              "Check the server connection and workspace configuration.",
              "Kiểm tra kết nối và cấu hình máy chủ.",
            )}
          </p>
          <Button onClick={() => location.reload()}>{t("Retry", "Thử lại")}</Button>
        </div>
      </main>
    )
  if (switching || !session)
    return (
      <main className="load-page">
        <div role="status">
          <Brand />
          <p className="muted">{t("Opening workspace…", "Đang mở…")}</p>
        </div>
      </main>
    )
  if (login || !actor || !w)
    return (
      <main className="auth-page">
        <form
          className="panel stack auth-box"
          action={session.demo ? undefined : "/api/auth/login"}
          method="get"
          onSubmit={(e) => {
            if (!session.demo) return
            e.preventDefault()
            if (path === "/invite") {
              void act("join", { code: new FormData(e.currentTarget).get("code") })
              return
            }
            void act("login", { id: new FormData(e.currentTarget).get("user") })
          }}
        >
          <Brand />
          <h1>
            {path === "/invite" ? t("Join an organization", "Tham gia tổ chức") : t("Sign in", "Đăng nhập")}
          </h1>
          {params.get("error") === "oidc" && (
            <p role="alert" className="notice danger">
              {t("Sign-in could not be completed. Please retry.", "Đăng nhập chưa thành công. Hãy thử lại.")}
            </p>
          )}
          {session.demo ? (
            <>
              <div className="notice warning">
                {t("Local simulation. Use synthetic data only.", "Mô phỏng cục bộ. Chỉ sử dụng dữ liệu mẫu.")}
              </div>
              {path === "/invite" ? (
                <label className="field">
                  {t("Invitation code", "Mã mời")}
                  <input name="code" required maxLength={80} autoComplete="off" />
                </label>
              ) : (
                <label className="field">
                  {t("Demo profile", "Tài khoản mẫu")}
                  <select name="user" defaultValue={actor?.id}>
                    {session.profiles.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name} ·{" "}
                        {m.roles.length > 1
                          ? t("All roles", "Mọi vai trò")
                          : m.roles.map((role) => t(role, roles[role])).join(", ")}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              <Button type="submit" disabled={pending}>
                {path === "/invite" ? t("Accept invitation", "Chấp nhận lời mời") : t("Continue", "Tiếp tục")}
              </Button>
              <Button
                variant="outline"
                onClick={() => router.push(path === "/invite" ? "/login" : "/invite")}
              >
                {path === "/invite"
                  ? t("Back to sign in", "Quay lại đăng nhập")
                  : t("Use an invitation code", "Nhập mã mời")}
              </Button>
            </>
          ) : (
            <Button type="submit">{t("Sign in with SSO", "Đăng nhập SSO")}</Button>
          )}
          <Button variant="ghost" onClick={() => setLocale(locale === "en" ? "vi" : "en")}>
            {t("Tiếng Việt", "English")}
          </Button>
        </form>
        {flash}
      </main>
    )
  const switchTenant = async (id: string) => {
    await act("select", { id })
  }
  const logout = async () => {
    await act("logout", {})
  }
  const formatter = new Intl.DateTimeFormat(locale === "en" ? "en-GB" : "vi-VN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    timeZone: "Asia/Ho_Chi_Minh",
  })
  const known =
    entries.some(([key]) => path === "/" + key || path.startsWith("/" + key + "/")) ||
    (path === "/showcase" && process.env.NODE_ENV === "development")
  return (
    <AppContext.Provider
      value={{
        path,
        actor,
        w,
        session: { ...session, actor },
        t,
        locale,
        pending,
        act,
        setLocale,
        switchTenant,
        logout,
        can: (...roles) => hasRole(actor, ...roles),
        go: (href) => router.push(href),
        notify: (message) => show({ message }),
        reload: () => location.reload(),
        money: (value) => formatVnd(value, locale),
        date: (iso) => {
          const d = new Date(iso)
          return Number.isNaN(d.valueOf())
            ? "—"
            : formatter.format(d) +
                (iso.length > 10
                  ? " · " +
                    d.toLocaleTimeString("en-GB", {
                      hour: "2-digit",
                      minute: "2-digit",
                      timeZone: "Asia/Ho_Chi_Minh",
                    })
                  : "")
        },
      }}
    >
      {path === "/select-organization" || (!session.demo && !session.tenant) ? (
        <main className="auth-page">
          <div className="panel stack auth-box">
            <Brand />
            <h1>{t("Select organization", "Chọn tổ chức")}</h1>
            <p className="muted">{actor.name}</p>
            {session.orgs.map((org) => (
              <Button key={org.id} variant="outline" onClick={() => switchTenant(org.id)}>
                {org.name}
                {w.id === org.id && <Badge tone="success">{t("Current", "Hiện tại")}</Badge>}
              </Button>
            ))}
            {session.demo && hasRole(actor, "Admin") && <CreateOrganization />}
            <Button variant="ghost" onClick={logout}>
              {t("Sign out", "Đăng xuất")}
            </Button>
          </div>
        </main>
      ) : !session.demo && /^\/(catalog|suppliers|offers)(\/|$)/.test(path) ? (
        <Shell>
          <Catalog key={w.id + path} />
        </Shell>
      ) : !session.demo && /^\/documents(\/|$)/.test(path) ? (
        <Shell>
          <Documents key={w.id + path} />
        </Shell>
      ) : !session.demo && /^\/review(\/|$)/.test(path) ? (
        <Shell>
          <Review key={w.id + path} />
        </Shell>
      ) : !session.demo && /^\/(purchase-requests|purchase-orders|approvals)(\/|$)/.test(path) ? (
        <Shell>
          <Procurement key={w.id + path} />
        </Shell>
      ) : !session.demo && /^\/(receipts|receiving|inventory|invoices)(\/|$)/.test(path) ? (
        <Shell>
          <Fulfillment key={w.id + path} />
        </Shell>
      ) : !session.demo && /^\/operations\/(jobs|evaluations)(\/|$)/.test(path) ? (
        <Shell>
          <Operations key={w.id + path} />
        </Shell>
      ) : !session.demo && /^\/(dashboard|reports|exports|audit)(\/|$)/.test(path) ? (
        <Shell>
          <Reporting key={w.id + path} />
        </Shell>
      ) : !session.demo && /^\/copilot(\/|$)/.test(path) && w.permissions?.includes("copilot.read") ? (
        <Shell>
          <Copilot key={w.id + path} />
        </Shell>
      ) : !session.demo ? (
        <main className="page-content" data-query-scope={keyForWorkspace[1]}>
          <div className="between">
            <div className="row">
              <Brand />
              <Badge tone="warning">{t("Simulation", "Mô phỏng")}</Badge>
              <strong>{w.name}</strong>
            </div>
            <div className="row">
              {w.permissions?.includes("catalog.read") && (
                <Button asChild>
                  <Link href="/catalog">{t("Products & SKUs", "Sản phẩm & SKU")}</Link>
                </Button>
              )}
              {(w.permissions?.includes("document.read") || w.permissions?.includes("document.upload")) && (
                <Button variant="outline" asChild>
                  <Link href="/documents">{t("Documents", "Chứng từ")}</Link>
                </Button>
              )}
              {(w.permissions?.includes("review.read") ||
                w.permissions?.includes("review.decide") ||
                w.permissions?.includes("review.apply")) && (
                <Button variant="outline" asChild>
                  <Link href="/review">{t("Review queue", "Cần xem xét")}</Link>
                </Button>
              )}
              {(actor.roles.some((r) => ["Admin", "Buyer", "Approver", "Finance", "Warehouse", "Auditor"].includes(r)) ||
                w.permissions?.some((p) => p.startsWith("procurement.") || p.startsWith("po."))) && (
                <>
                  <Button variant="outline" asChild>
                    <Link href="/purchase-requests">{t("Purchase requests", "Yêu cầu mua")}</Link>
                  </Button>
                  <Button variant="outline" asChild>
                    <Link href="/purchase-orders">{t("Purchase orders", "Đơn mua hàng")}</Link>
                  </Button>
                </>
              )}
              {(actor.roles.some((r) => ["Admin", "Approver"].includes(r)) ||
                w.permissions?.some((p) => p === "po.approve" || p === "procurement.approve")) && (
                <Button variant="outline" asChild>
                  <Link href="/approvals">{t("Approvals", "Phê duyệt")}</Link>
                </Button>
              )}
              {(actor.roles.some((r) => ["Admin", "Warehouse", "Buyer", "Approver", "Finance", "Auditor"].includes(r)) ||
                w.permissions?.some((p) => p.startsWith("receiving.") || p.startsWith("inventory."))) && (
                <>
                  <Button variant="outline" asChild>
                    <Link href="/receipts">{t("Receipts", "Phiếu nhập")}</Link>
                  </Button>
                  <Button variant="outline" asChild>
                    <Link href="/inventory">{t("Inventory", "Tồn kho")}</Link>
                  </Button>
                </>
              )}
              {(actor.roles.some((r) => ["Admin", "Finance", "Buyer", "Auditor"].includes(r)) ||
                w.permissions?.some((p) => p.startsWith("invoice."))) && (
                <Button variant="outline" asChild>
                  <Link href="/invoices">{t("Invoices", "Hóa đơn")}</Link>
                </Button>
              )}
              {(w.permissions?.includes("job.inspect") || w.permissions?.includes("job.retry")) && (
                <Button variant="outline" asChild>
                  <Link href="/operations/jobs">{t("Processing jobs", "Tác vụ xử lý")}</Link>
                </Button>
              )}
              <Button variant="outline" onClick={() => router.push("/select-organization")}>
                {t("Switch organization", "Chuyển tổ chức")}
              </Button>
              <Button variant="ghost" onClick={() => setLocale(locale === "en" ? "vi" : "en")}>
                {t("Tiếng Việt", "English")}
              </Button>
              <Button variant="outline" onClick={logout}>
                {t("Sign out", "Đăng xuất")}
              </Button>
            </div>
          </div>
          <Foundation key={w.id} />
        </main>
      ) : (
        <Shell>
          {known && allowed(actor, path) ? (
            <Content path={path} key={path} />
          ) : (
            <Empty
              title={
                known
                  ? t("Access restricted", "Không có quyền truy cập")
                  : t("Page not found", "Không tìm thấy trang")
              }
            >
              <Button onClick={() => router.push("/dashboard")}>
                {t("Go to dashboard", "Về tổng quan")}
              </Button>
            </Empty>
          )}
        </Shell>
      )}
      {flash}
    </AppContext.Provider>
  )
}
export function Client() {
  const [client] = useState(() => new QueryClient())
  return (
    <QueryClientProvider client={client}>
      <Provider />
    </QueryClientProvider>
  )
}
