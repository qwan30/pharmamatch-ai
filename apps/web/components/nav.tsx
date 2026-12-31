"use client"
import { useState, useEffect, useRef, type ReactNode } from "react"
import Link from "next/link"
import * as Menu from "@radix-ui/react-dropdown-menu"
import {
  LayoutDashboard,
  Files,
  ListChecks,
  ClipboardList,
  CircleCheck,
  ShoppingCart,
  PackageCheck,
  Pill,
  Truck,
  Tags,
  Boxes,
  ReceiptText,
  ChartNoAxesCombined,
  FileDown,
  Sparkles,
  Activity,
  FlaskConical,
  ScrollText,
  Settings2,
  ChevronDown,
  ChevronsUpDown,
  LogOut,
  UserRound,
  Languages,
  PanelLeftClose,
  PanelLeftOpen,
  Building2,
  type LucideIcon,
} from "lucide-react"
import { useApp } from "@/lib/app"
import { allowed } from "@/lib/navigation"
import { roles } from "@/lib/labels"
import { Button } from "./ui"

type Entry = [string, string, string, LucideIcon]
const groups: [string, string, Entry[]][] = [
  [
    "Workspace",
    "Không gian làm việc",
    [
      ["dashboard", "Dashboard", "Tổng quan", LayoutDashboard],
      ["documents", "Documents", "Chứng từ", Files],
      ["review", "Review queue", "Cần xem xét", ListChecks],
    ],
  ],
  [
    "Procurement",
    "Mua hàng",
    [
      ["purchase-requests", "Purchase requests", "Yêu cầu mua", ClipboardList],
      ["approvals", "Approvals", "Phê duyệt", CircleCheck],
      ["purchase-orders", "Purchase orders", "Đơn mua hàng", ShoppingCart],
      ["receipts", "Receipts", "Phiếu nhập", PackageCheck],
    ],
  ],
  [
    "Catalog & suppliers",
    "Danh mục & nhà cung cấp",
    [
      ["catalog", "Products & SKUs", "Sản phẩm & SKU", Pill],
      ["suppliers", "Suppliers", "Nhà cung cấp", Truck],
      ["offers", "Offers", "Báo giá", Tags],
    ],
  ],
  [
    "Inventory & finance",
    "Kho & tài chính",
    [
      ["inventory", "Inventory", "Tồn kho", Boxes],
      ["invoices", "Invoices", "Hóa đơn", ReceiptText],
      ["reports", "Reports", "Báo cáo", ChartNoAxesCombined],
      ["exports", "Exports", "Tệp xuất", FileDown],
    ],
  ],
  [
    "AI workspace",
    "Trợ lý AI",
    [
      ["copilot", "Copilot", "Trợ lý", Sparkles],
      ["operations/jobs", "Processing jobs", "Tác vụ xử lý", Activity],
      ["operations/evaluations", "Evaluations", "Đánh giá", FlaskConical],
    ],
  ],
  ["Governance", "Quản trị", [["audit", "Audit log", "Nhật ký kiểm toán", ScrollText]]],
]
const settings: Entry = ["settings", "Settings", "Cài đặt", Settings2]
export const entries = [...groups.flatMap((g) => g[2]), settings]
export function servicePage(route: string, permissions?: string[], actorRoles: string[] = []) {
  if (permissions?.includes("portal.submit")) return route === "documents"
  if (route === "settings") return true
  if (route === "dashboard") return !!permissions?.includes("report.procurement.read")
  if (route === "reports") return !!permissions?.some((p) => p === "report.procurement.read" || p === "report.ai.read")
  if (route === "audit") return !!permissions?.includes("audit.read")
  if (route === "exports") return !!permissions?.includes("report.procurement.read")
  if (route === "copilot") return !!permissions?.includes("copilot.read")
  if (["catalog", "suppliers", "offers"].includes(route)) return !!permissions?.includes("catalog.read")
  if (route === "documents") return !!(permissions?.includes("document.read") || permissions?.includes("document.upload"))
  if (route === "review")
    return !!(
      permissions?.includes("review.read") ||
      permissions?.includes("review.decide") ||
      permissions?.includes("review.apply")
    )
  if (route === "purchase-requests")
    return !!(
      permissions?.some((p) => p === "procurement.read" || p === "procurement.write" || p === "pr.read") ||
      actorRoles.some((r) => ["Admin", "Buyer", "Approver", "Finance", "Auditor"].includes(r))
    )
  if (route === "purchase-orders")
    return !!(
      permissions?.some((p) => p === "procurement.read" || p === "po.read" || p === "po.approve") ||
      actorRoles.some((r) => ["Admin", "Buyer", "Approver", "Finance", "Warehouse", "Auditor"].includes(r))
    )
  if (route === "approvals")
    return !!(
      permissions?.some((p) => p === "po.approve" || p === "procurement.approve") ||
      actorRoles.some((r) => ["Admin", "Approver"].includes(r))
    )
  if (route === "receipts" || route === "receiving")
    return !!(
      permissions?.some((p) => p === "receiving.read" || p === "receiving.write") ||
      actorRoles.some((r) => ["Admin", "Warehouse", "Buyer", "Approver", "Finance", "Auditor"].includes(r))
    )
  if (route === "inventory")
    return !!(
      permissions?.some((p) => p === "inventory.read" || p === "inventory.write" || p === "inventory.approve") ||
      actorRoles.some((r) => ["Admin", "Warehouse", "Buyer", "Approver", "Finance", "Auditor"].includes(r))
    )
  if (route === "invoices")
    return !!(
      permissions?.some((p) => p === "invoice.read" || p === "invoice.write" || p === "invoice.approve") ||
      actorRoles.some((r) => ["Admin", "Finance", "Buyer", "Auditor"].includes(r))
    )
  if (route === "operations/jobs") return !!(permissions?.includes("job.inspect") || permissions?.includes("job.retry"))
  if (route === "operations/evaluations") return !!permissions?.includes("evaluation.manage")
  return false
}
export function useQueueCounts() {
  const { w } = useApp()
  return {
    approvals:
      w.orders.filter((o) => o.status === "SUBMITTED").length +
      w.stock.filter((s) => s.status === "SUBMITTED").length,
    review: w.documents
      .flatMap((d) => (d.status === "NEEDS_REVIEW" ? d.rows : []))
      .filter((r) => ["NEEDS_REVIEW", "REJECTED_CONFLICT", "UNMATCHED"].includes(r.status)).length,
    invoices: w.invoices.filter((i) => i.status === "EXCEPTION").length,
  }
}
export function Brand() {
  return (
    <span className="brand">
      <svg viewBox="0 0 36 36" width="33" height="33" fill="currentColor" aria-hidden="true">
        <path d="M2 15C2 7 8 2 16 2h8L9 17c-3 3-3 8 0 11C4 25 2 21 2 15Z" />
        <path d="M34 21c0 8-6 13-14 13h-8l15-15c3-3 3-8 0-11 5 3 7 7 7 13Z" />
        <rect x="14" y="3" width="8" height="30" rx="4" transform="rotate(45 18 18)" />
      </svg>
      <span>
        PharmaMatch <em>AI</em>
      </span>
    </span>
  )
}
export function Avatar({ name, tone = 0 }: { name: string; tone?: number }) {
  return (
    <span aria-hidden="true" className={"avatar tone-" + (tone % 4)}>
      {name
        .split(" ")
        .map((n) => n[0])
        .filter(Boolean)
        .slice(0, 2)
        .join("")
        .toUpperCase()}
    </span>
  )
}
export function Popover({ children, trigger }: { children: ReactNode; trigger: ReactNode }) {
  return (
    <Menu.Root>
      <Menu.Trigger asChild>{trigger}</Menu.Trigger>
      <Menu.Portal>
        <Menu.Content className="popup" align="end" sideOffset={6} collisionPadding={10}>
          {children}
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
  )
}
function Account() {
  const { actor, t, logout, go, locale, setLocale, session } = useApp()
  return (
    <Popover
      trigger={
        <button className="account" title={t("Account menu", "Tài khoản")}>
          <Avatar name={actor.name} />
          <span>
            <strong>{actor.name}</strong>
            <small>{t(actor.roles[0], roles[actor.roles[0]])}</small>
          </span>
          <span className="sr-only">{t("Account menu", "Tài khoản")}</span>
          <ChevronsUpDown size={16} />
        </button>
      }
    >
      <Menu.Label>{actor.name}</Menu.Label>
      <Menu.Item onSelect={() => go("/select-organization")}>
        <Building2 />
        {t("Switch organization", "Chuyển tổ chức")}
      </Menu.Item>
      {session.demo && (
        <Menu.Item onSelect={() => go("/login")}>
          <UserRound />
          {t("Switch demo user", "Đổi tài khoản mẫu")}
        </Menu.Item>
      )}
      <Menu.Item onSelect={() => setLocale(locale === "en" ? "vi" : "en")}>
        <Languages />
        {t("Tiếng Việt", "English")}
      </Menu.Item>
      <Menu.Item onSelect={() => void logout()}>
        <LogOut />
        {t("Sign out", "Đăng xuất")}
      </Menu.Item>
    </Popover>
  )
}
export function Sidebar({
  onClose,
  toggle,
  compact = false,
}: {
  onClose?: () => void
  toggle?: () => void
  compact?: boolean
}) {
  const { actor, t, path, session, w } = useApp()
  const counts: Record<string, number> = useQueueCounts()
  const nav = useRef<HTMLElement>(null)
  useEffect(() => {
    const rail = nav.current
    const active = rail?.querySelector<HTMLElement>('a[aria-current="page"]')
    if (!active || !rail) return
    const area = rail.getBoundingClientRect()
    const item = active.getBoundingClientRect()
    if (item.bottom > area.bottom || item.top < area.top)
      rail.scrollTop += item.top - area.top - rail.clientHeight / 2
  }, [path])
  const [hidden, setHidden] = useState<string[]>([])
  const visible = ([key]: Entry) =>
    session.demo ? allowed(actor, "/" + key) : servicePage(key, w.permissions, actor.roles)
  function link([key, en, vi, Icon]: Entry) {
    const href = "/" + key
    return (
      <Link
        href={href}
        key={href}
        className="nav-link"
        title={t(en, vi)}
        aria-current={
          path === href ||
          path.startsWith(href + "/") ||
          (key === "receipts" && (path === "/receiving" || path.startsWith("/receiving/")))
            ? "page"
            : undefined
        }
        onClick={onClose}
      >
        <Icon size={18} />
        <span>{t(en, vi)}</span>
        {counts[key] > 0 && <small>{counts[key]}</small>}
      </Link>
    )
  }
  return (
    <div className="rail">
      <div className="rail-head">
        <Link
          href={
            session.demo
              ? "/dashboard"
              : w.permissions?.includes("catalog.read")
                ? "/catalog"
                : w.permissions?.includes("portal.submit") || w.permissions?.includes("document.read") || w.permissions?.includes("document.upload")
                  ? "/documents"
                  : w.permissions?.includes("job.inspect") || w.permissions?.includes("job.retry")
                    ? "/operations/jobs"
                    : "/settings"
          }
          onClick={onClose}
          aria-label="PharmaMatch AI"
        >
          <Brand />
        </Link>
        {toggle && (
          <Button
            variant="ghost"
            size="icon"
            className="rail-toggle"
            onClick={toggle}
            aria-label={
              compact ? t("Expand sidebar", "Mở thanh bên") : t("Collapse sidebar", "Thu gọn thanh bên")
            }
          >
            {compact ? <PanelLeftOpen /> : <PanelLeftClose />}
          </Button>
        )}
      </div>
      <nav ref={nav} aria-label={t("Main navigation", "Điều hướng chính")}>
        {groups.map(([en, vi, items]) => {
          const open = !hidden.includes(en) || compact
          const links = items.filter(visible)
          if (!links.length) return null
          return (
            <div key={en} className="nav-group">
              <button
                className="nav-caption"
                aria-expanded={open}
                onClick={() => setHidden(open ? [...hidden, en] : hidden.filter((k) => k !== en))}
              >
                {t(en, vi)}
                <ChevronDown size={13} />
              </button>
              {open && links.map(link)}
            </div>
          )
        })}
      </nav>
      <div className="rail-footer">
        {visible(settings) && link(settings)}
        <Account />
      </div>
    </div>
  )
}
