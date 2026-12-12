import Link from "next/link"
import { useEffect, useState, type ReactNode } from "react"
import { ArrowLeft, ChevronLeft, ChevronRight, TriangleAlert } from "lucide-react"
import { Button, Empty, Modal, Search, Tabs } from "@/components/ui"
import { useApp } from "@/lib/app"
import { statuses } from "@/lib/labels"
import { messages } from "./messages"
import { productAt } from "./calculations"

type Identified = { id: string; name: string }
export const nameOf = (rows: Identified[], id: string) => rows.find((x) => x.id === id)?.name ?? id

export function Back({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link className="buy-back link" href={href}>
      <ArrowLeft size={15} />
      {children}
    </Link>
  )
}

export function Missing() {
  const { t, path } = useApp()
  return (
    <Empty title={t("Record unavailable", "Không tìm thấy bản ghi")}>
      <Back href={"/" + path.split("/")[1]}>{t("Back to list", "Quay lại danh sách")}</Back>
    </Empty>
  )
}

export function Issue({ code }: { code: string }) {
  const { t } = useApp()
  return (
    <div className="notice danger buy-issue" role="alert">
      <TriangleAlert size={17} />
      <span>
        {messages[code] ? t(...messages[code]) : code}
        <small>{code}</small>
      </span>
    </div>
  )
}

export function Sku({ id, version }: { id: string; version?: number }) {
  const { w, t } = useApp()
  const p = productAt(w, id, version)
  return (
    <div className="buy-sku">
      <Link className="link" href={"/catalog/" + id}>
        {p?.name ?? id}
      </Link>
      <div className="muted small">
        {[id, version ? "v" + version : undefined, p?.pack, p?.manufacturer].filter(Boolean).join(" · ")}
        {!p && version !== undefined && (
          <span className="notice warning">{t("Revision unavailable", "Chưa có phiên bản")}</span>
        )}
      </div>
    </div>
  )
}

export function WarehouseField({
  value,
  onChange,
  disabled,
}: {
  value: string
  onChange: (v: string) => void
  disabled?: boolean
}) {
  const { t, w } = useApp()
  return (
    <label className="field">
      {t("Warehouse", "Kho")}
      <select required value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)}>
        <option value="">{t("Choose warehouse", "Chọn kho")}</option>
        {w.warehouses
          .filter((h) => h.active)
          .map((h) => (
            <option key={h.id} value={h.id}>
              {h.name}
            </option>
          ))}
      </select>
    </label>
  )
}

export function MoneySummary({ amounts }: { amounts: { subtotal: number; tax: number; total: number } }) {
  const { t, money } = useApp()
  return (
    <dl className="buy-summary numeric">
      {[
        [t("Subtotal", "Tạm tính"), amounts.subtotal],
        [t("Discount", "Chiết khấu"), 0],
        [t("Tax (5%)", "Thuế (5%)"), amounts.tax],
        [t("Shipping", "Phí vận chuyển"), 0],
        [t("Total", "Tổng cộng"), amounts.total],
      ].map(([k, v]) => (
        <div key={k}>
          <dt>{k}</dt>
          <dd>{money(Number(v))}</dd>
        </div>
      ))}
    </dl>
  )
}

export function Confirm({
  label,
  children,
  operation,
  data,
  reason,
  danger,
  secondary,
  disabled,
  onDone,
}: {
  label: string
  children: ReactNode
  operation: string
  data: Record<string, unknown>
  reason?: boolean
  danger?: boolean
  secondary?: boolean
  disabled?: boolean
  onDone?: () => void
}) {
  const { act, t, pending, w } = useApp()
  const [text, setText] = useState("")
  const [version, setVersion] = useState<number>()
  const stale = version !== w.version
  const close = () => {
    if (!pending) {
      setVersion(undefined)
      setText("")
    }
  }
  return (
    <>
      <Button
        variant={danger ? "danger" : secondary ? "outline" : "primary"}
        disabled={disabled || pending}
        onClick={() => setVersion(w.version)}
      >
        {label}
      </Button>
      <Modal title={label} open={version !== undefined} onClose={close}>
        <form
          className="stack"
          onSubmit={async (e) => {
            e.preventDefault()
            if (stale || pending) return
            const result = await act(
              "purchasing." + operation,
              reason ? { ...data, reason: text.trim() } : data,
            )
            if (result) {
              close()
              onDone?.()
            }
          }}
        >
          {children}
          {reason && (
            <label className="field">
              {t("Reason", "Lý do")}
              <textarea required maxLength={1000} value={text} onChange={(e) => setText(e.target.value)} />
            </label>
          )}
          {stale && <Issue code="BAD_STATE" />}
          <div className="actions">
            <Button disabled={pending} variant="outline" onClick={close}>
              {t("Back", "Quay lại")}
            </Button>
            <Button
              type="submit"
              variant={danger ? "destructive" : "primary"}
              disabled={pending || stale || (reason && !text.trim())}
            >
              {label}
            </Button>
          </div>
        </form>
      </Modal>
    </>
  )
}

export function useLeavePrompt(dirty: boolean) {
  const { t } = useApp()
  useEffect(() => {
    if (!dirty) return
    const warn = (e: BeforeUnloadEvent) => e.preventDefault()
    const click = (e: MouseEvent) => {
      if (
        e.target instanceof Element &&
        e.target.closest("a[href]") &&
        !window.confirm(t("Discard unsaved changes?", "Bỏ thay đổi chưa lưu?"))
      ) {
        e.preventDefault()
        e.stopPropagation()
      }
    }
    window.addEventListener("beforeunload", warn)
    document.addEventListener("click", click, true)
    return () => {
      window.removeEventListener("beforeunload", warn)
      document.removeEventListener("click", click, true)
    }
  }, [dirty, t])
}

export function Grid<T extends { id: string; status?: string }>({
  rows,
  heads,
  render,
  search,
  placeholder,
  empty,
  filters,
}: {
  rows: T[]
  heads: string[]
  render: (row: T) => ReactNode
  search?: (row: T) => string
  placeholder?: string
  empty?: string
  filters?: ReactNode
}) {
  const { t } = useApp()
  const [query, setQuery] = useState("")
  const [status, setStatus] = useState("")
  const [index, setIndex] = useState(0)
  const matches = search
    ? rows.filter((r) => search(r).toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()))
    : rows
  const states = [...new Set(rows.map((r) => r.status).filter((v): v is string => Boolean(v)))]
  const items = ["", ...states].map((value) => ({
    value,
    label: value ? t(statuses[value]?.[0] ?? value, statuses[value]?.[1] ?? value) : t("All", "Tất cả"),
    count: value ? matches.filter((r) => r.status === value).length : matches.length,
  }))
  const filtered = status ? matches.filter((r) => r.status === status) : matches
  const pages = Math.ceil(filtered.length / 25)
  const page = Math.max(0, Math.min(index, pages - 1))
  return (
    <div className="stack">
      {!!(search || filters) && (
        <div className="toolbar">
          {search && (
            <Search
              value={query}
              onChange={(q) => {
                setQuery(q)
                setIndex(0)
              }}
              placeholder={placeholder ?? t("Search", "Tìm kiếm")}
            />
          )}
          {filters}
        </div>
      )}
      {(states.length > 1 || status) && (
        <Tabs
          items={items}
          value={status}
          onChange={(v) => {
            setStatus(v)
            setIndex(0)
          }}
        />
      )}
      {filtered.length ? (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                {heads.map((head) => (
                  <th key={head}>{head}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filtered.slice(page * 25, page * 25 + 25).map((r) => (
                <tr key={r.id}>{render(r)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <Empty
          title={
            query || status
              ? t("No matching results", "Không có kết quả phù hợp")
              : (empty ?? t("No records yet", "Chưa có dữ liệu"))
          }
        >
          {(query || status) && (
            <Button
              variant="outline"
              onClick={() => {
                setQuery("")
                setStatus("")
              }}
            >
              {t("Clear filters", "Xóa bộ lọc")}
            </Button>
          )}
        </Empty>
      )}
      {pages > 1 && (
        <div className="actions">
          <Button
            size="icon"
            variant="outline"
            aria-label={t("Previous", "Trước")}
            disabled={page === 0}
            onClick={() => setIndex(page - 1)}
          >
            <ChevronLeft />
          </Button>
          {page + 1} / {pages}
          <Button
            size="icon"
            variant="outline"
            aria-label={t("Next", "Sau")}
            disabled={page >= pages - 1}
            onClick={() => setIndex(page + 1)}
          >
            <ChevronRight />
          </Button>
        </div>
      )}
    </div>
  )
}
