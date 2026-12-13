"use client"
import Link from "next/link"
import { useEffect, useState, type ReactNode } from "react"
import * as Menu from "@radix-ui/react-dropdown-menu"
import * as Dialog from "@radix-ui/react-dialog"
import {
  Bell,
  Building2,
  Check,
  ChevronDown,
  Menu as Bars,
  Search as Glass,
  Settings,
  X,
  ArrowUpRight,
} from "lucide-react"
import { useApp } from "@/lib/app"
import { allowed } from "@/lib/navigation"
import { entries, Sidebar, Popover, useQueueCounts, servicePage } from "./nav"
import { Badge, Button, Modal, Search, Empty } from "./ui"

function SearchDialog({ close }: { close: () => void }) {
  const { t, w, actor, go, session } = useApp()
  const [term, setTerm] = useState("")
  const all = [
    ...entries.map(([key, en, vi]) => ({ href: "/" + key, name: t(en, vi), id: "" })),
    ...[
      ["catalog", w.products],
      ["documents", w.documents],
      ["purchase-orders", w.orders],
      ["suppliers", w.suppliers],
      ["purchase-requests", w.requests],
      ["invoices", w.invoices],
    ].flatMap(([key, rows]) =>
      typeof rows === "string"
        ? []
        : rows.map((row) => ({
            href: "/" + key + "/" + row.id,
            id: row.id,
            name: "name" in row ? row.name : "title" in row ? row.title : row.number,
          })),
    ),
  ]
  const results = all
    .filter(
      (item) =>
        (session.demo ? allowed(actor, item.href) : servicePage(item.href.slice(1), w.permissions, actor.roles)) &&
        (item.name + " " + item.id).toLowerCase().includes(term.trim().toLowerCase()),
    )
    .slice(0, 20)
  return (
    <Modal open onClose={close} title={t("Search workspace", "Tìm trong không gian làm việc")}>
      <form
        className="stack quick-search"
        onSubmit={(e) => {
          e.preventDefault()
          if (results[0]) {
            close()
            go(results[0].href)
          }
        }}
      >
        <Search
          placeholder={
            session.demo
              ? t("Search pages, SKUs, suppliers, orders…", "Tìm trang, SKU, nhà cung cấp, đơn hàng…")
              : t("Search pages…", "Tìm trang…")
          }
          value={term}
          onChange={setTerm}
        />
        <div>
          {results.length ? (
            results.map(({ href, name, id }) => (
              <Link href={href} className="between" key={href} onClick={close}>
                <span>{name}</span>
                <small className="muted row">
                  {id}
                  <ArrowUpRight size={15} />
                </small>
              </Link>
            ))
          ) : (
            <Empty title={t("No results", "Không có kết quả")} />
          )}
        </div>
      </form>
    </Modal>
  )
}
export function Shell({ children }: { children: ReactNode }) {
  const { actor, t, w, session, switchTenant, go, locale, setLocale, pending } = useApp()
  const [compact, setCompact] = useState(false)
  const [mobile, setMobile] = useState(false)
  const [search, setSearch] = useState(false)
  const counts: Record<string, number> = useQueueCounts()
  const alerts = entries.filter(([key]) => counts[key] > 0 && allowed(actor, "/" + key))
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (
        (e.metaKey || e.ctrlKey) &&
        e.key.toLowerCase() === "k" &&
        !document.querySelector("[role=dialog]")
      ) {
        e.preventDefault()
        setSearch(true)
      }
    }
    window.addEventListener("keydown", key)
    return () => window.removeEventListener("keydown", key)
  }, [])
  return (
    <div className={"workspace" + (compact ? " compact" : "")}>
      <a href="#content" className="skip-link">
        {t("Skip to content", "Đến nội dung")}
      </a>
      <aside className="desktop-nav">
        <Sidebar compact={compact} toggle={() => setCompact(!compact)} />
      </aside>
      <header className="topbar">
        <Dialog.Root open={mobile} onOpenChange={setMobile}>
          <Dialog.Trigger asChild>
            <Button
              size="icon"
              variant="ghost"
              className="mobile-toggle"
              aria-label={t("Open menu", "Mở trình đơn")}
            >
              <Bars />
            </Button>
          </Dialog.Trigger>
          <Dialog.Portal>
            <Dialog.Overlay className="backdrop" />
            <Dialog.Content className="drawer" aria-describedby={undefined}>
              <Dialog.Title className="sr-only">{t("Navigation", "Điều hướng")}</Dialog.Title>
              <Sidebar onClose={() => setMobile(false)} />
              <Dialog.Close asChild>
                <Button
                  className="drawer-close"
                  size="icon"
                  variant="ghost"
                  aria-label={t("Close menu", "Đóng trình đơn")}
                >
                  <X />
                </Button>
              </Dialog.Close>
            </Dialog.Content>
          </Dialog.Portal>
        </Dialog.Root>
        <button
          className="global-search"
          onClick={() => setSearch(true)}
          aria-label={t("Search workspace… Ctrl K", "Tìm kiếm… Ctrl K")}
        >
          <Glass size={17} />
          <span>{t("Search workspace…", "Tìm kiếm…")}</span>
          <kbd>Ctrl K</kbd>
        </button>
        <div className="utilities">
          <span title={t("Local simulation · synthetic data only", "Mô phỏng cục bộ · chỉ dùng dữ liệu mẫu")}>
            <Badge tone="warning">{t("Simulation", "Mô phỏng")}</Badge>
          </span>
          <Popover
            trigger={
              <button
                className="org-switch"
                disabled={pending}
                aria-label={w.name + " · " + t("Switch organization", "Chuyển tổ chức")}
              >
                <Building2 size={17} />
                <span>{w.name}</span>
                <ChevronDown size={14} />
              </button>
            }
          >
            <Menu.Label>{t("Organization", "Tổ chức")}</Menu.Label>
            {session.orgs.map((org) => (
              <Menu.Item key={org.id} onSelect={() => void switchTenant(org.id)}>
                {org.name}
                {org.id === w.id && <Check />}
              </Menu.Item>
            ))}
          </Popover>
          <button
            className="utility lang"
            aria-label={t("VI · Switch to Vietnamese", "EN · Chuyển sang tiếng Anh")}
            onClick={() => setLocale(locale === "en" ? "vi" : "en")}
          >
            {t("VI", "EN")}
          </button>
          {session.demo && (
            <Popover
              trigger={
                <button className="utility" aria-label={t("Notifications", "Thông báo")}>
                  <Bell size={18} />
                  {!!alerts.length && <i />}
                </button>
              }
            >
              <Menu.Label>{t("Needs attention", "Cần chú ý")}</Menu.Label>
              {alerts.length ? (
                alerts.map(([key, en, vi]) => (
                  <Menu.Item key={key} onSelect={() => go("/" + key)}>
                    {t(en, vi)}
                    <Badge tone="warning">{counts[key]}</Badge>
                  </Menu.Item>
                ))
              ) : (
                <Menu.Label>{t("You're up to date", "Không có thông báo mới")}</Menu.Label>
              )}
            </Popover>
          )}
          {(!session.demo || allowed(actor, "/settings")) && (
            <Link className="utility gear" href="/settings" aria-label={t("Settings", "Cài đặt")}>
              <Settings size={18} />
            </Link>
          )}
        </div>
      </header>
      <main id="content" tabIndex={-1} data-query-scope={w.id}>
        <div className="page-content">{children}</div>
      </main>
      {search && <SearchDialog close={() => setSearch(false)} />}
    </div>
  )
}
