"use client"
import { useState } from "react"
import { useSearchParams } from "next/navigation"
import Link from "next/link"
import {
  Check,
  Clock3,
  SlidersHorizontal,
  ArrowDownWideNarrow,
  X,
  ArrowUpRight,
  ShieldCheck,
  Flag,
  Package,
  AlertTriangle,
} from "lucide-react"
import { useApp, type Translate } from "@/lib/app"
import { PageHeader, Button, Modal, Badge, Empty, Tabs, Search, Status } from "@/components/ui"
import { Avatar } from "@/components/nav"
import { isParticipant, validOrder, productAt } from "@/features/purchasing/calculations"
import { Summary, state, type Item } from "./summary"

function submitted(i: Item) {
  return "lines" in i ? (i.submitted ?? i.created) : i.created
}
function title(i: Item, t: Translate) {
  return "lines" in i
    ? i.title
    : i.kind === "returns"
      ? t("Supplier return", "Trả nhà cung cấp")
      : t("Stock adjustment", "Điều chỉnh kho")
}
function Timeline({ item }: { item: Item }) {
  const { t, w, date } = useApp()
  const steps =
    "lines" in item
      ? item.steps
      : [
          { title: "Submitted", by: item.author, at: item.created },
          { title: "Stock approval", by: item.decidedBy, at: item.decidedAt },
        ]
  const names: Record<string, string> = {
    Submitted: "Đã gửi",
    "Procurement review": "Duyệt mua hàng",
    "Stock approval": "Duyệt kho",
    "Final approval": "Phê duyệt cuối",
  }
  if (!steps?.length) return null
  return (
    <ol className="ap-steps">
      {steps.map((s, i) => {
        const current = steps.findIndex((x) => !x.by) === i
        const rejected = current && item.status === "REJECTED"
        const by = rejected ? item.decidedBy : s.by
        const at = rejected ? item.decidedAt : s.at
        return (
          <li
            key={i}
            className={rejected ? "rejected" : s.by ? "done" : current ? "current" : ""}
            aria-current={current && !rejected ? "step" : undefined}
          >
            <span>{s.by ? <Check size={15} /> : rejected ? <X size={15} /> : i + 1}</span>
            <div>
              <b>{t(s.title, names[s.title] ?? s.title)}</b>
              <small>
                {rejected ? t("Rejected · ", "Đã từ chối · ") : ""}
                {by
                  ? w.members.find((m) => m.id === by)?.name
                  : current
                    ? t("Current step", "Bước hiện tại")
                    : t("Upcoming", "Tiếp theo")}
                {at && " · " + date(at)}
              </small>
            </div>
          </li>
        )
      })}
    </ol>
  )
}
function ApprovalCard({ item, now }: { item: Item; now: number }) {
  const { t, w, money, actor, act, pending, notify, date } = useApp()
  const [decision, setDecision] = useState<"approve" | "reject" | null>(null)
  const [reason, setReason] = useState("")
  const order = "lines" in item ? item : null
  const lot = "lotId" in item ? w.lots.find((l) => l.id === item.lotId) : null
  const wh = w.warehouses.find((h) => h.id === (order?.warehouse ?? lot?.warehouse))
  const user = w.members.find((m) => m.id === item.author)
  const supplier = w.suppliers.find((s) => s.id === order?.supplier)
  const when = submitted(item)
  const mins = Math.max(0, Math.floor((now - Date.parse(when)) / 60000))
  const elapsed =
    mins < 60 ? mins + t(" min", " phút") : Math.floor(mins / 60) + t("h ", "g ") + (mins % 60) + t("m", "p")
  const waiting = item.status === "SUBMITTED"
  const self =
    (order ? isParticipant(order, actor.id) : item.author === actor.id) ||
    order?.steps?.some((s) => s.by === actor.id)
  const valid =
    "lines" in item
      ? validOrder(w, item)
      : lot && lot.units + item.delta >= 0 && lot.version === item.lotVersion
  const amount =
    "lines" in item
      ? money(item.total)
      : (item.delta > 0 ? "+" : "") + item.delta.toLocaleString(t("en-US", "vi-VN")) + t(" units", " đơn vị")
  const heading = title(item, t)
  const close = () => {
    if (!pending) {
      setDecision(null)
      setReason("")
    }
  }
  const accept = decision === "approve"
  const packs = order?.lines.reduce((n, line) => n + line.qty, 0)
  const href = order ? "/purchase-orders/" + item.id : "/inventory/" + ("kind" in item ? item.kind : "lots")
  async function commit() {
    const result = await act("approval.decide", { id: item.id, decision, reason })
    if (result) {
      close()
      notify(t("Decision saved for ", "Đã ghi nhận quyết định cho ") + item.id)
    }
  }
  return (
    <article className="frame ap-card">
      <div>
        <div className="ap-identity">
          <Avatar name={user?.name ?? item.author} tone={item.author === "minh" ? 1 : 2} />
          <div>
            <div className="row">
              <h3>{heading}</h3>
              {order?.priority && (
                <Badge tone="priority">
                  <Flag size={12} />
                  {t("High priority", "Ưu tiên cao")}
                </Badge>
              )}
              {!waiting && <Status value={state(item)} />}
            </div>
            <p className="muted">
              {user?.name} · {wh?.name} · <time dateTime={when}>{date(when)}</time>
            </p>
          </div>
          <div className="ap-amount">
            <strong data-testid="exact-total-vnd">{amount}</strong>
            <small>
              {item.id} · v{item.version}
            </small>
          </div>
        </div>
        <div className="between ap-note">
          <span>{order?.note ?? item.reason}</span>
          {waiting && (
            <span>
              <Clock3 size={14} />
              {t("Waiting", "Chờ")} {elapsed}
            </span>
          )}
        </div>
        <Timeline item={item} />
        <div className="ap-impact">
          <div>
            <Package size={17} />
            <span>
              {order ? (
                <>
                  {supplier?.name} · {order.lines.length} {t("SKUs", "SKU")} · {packs} {t("packs", "hộp")}
                </>
              ) : (
                <>
                  {lot?.sku} · {lot?.lot} · {item.id}
                </>
              )}
            </span>
          </div>
          {waiting ? (
            <div className={valid ? "valid" : "invalid"}>
              {valid ? <ShieldCheck size={16} /> : <AlertTriangle size={16} />}
              {valid
                ? order
                  ? t("Offer & SKU revisions verified", "Đã kiểm tra phiên bản SKU và giá")
                  : t("Balance verified", "Đã kiểm tra tồn kho")
                : t("Changed terms · revision required", "Thông tin đã đổi · cần sửa lại")}
            </div>
          ) : (
            <div>{item.reason}</div>
          )}
        </div>
        {waiting && self && (
          <p className="notice">
            {t("Another approver must make this decision.", "Cần người phê duyệt khác quyết định.")}
          </p>
        )}
        <div className="row">
          {waiting && !self && (
            <>
              <Button variant="approve" disabled={!valid || pending} onClick={() => setDecision("approve")}>
                <Check />
                {t("Approve", "Phê duyệt")}
              </Button>
              {order && (
                <Button variant="danger" disabled={pending} onClick={() => setDecision("reject")}>
                  <X />
                  {t("Reject", "Từ chối")}
                </Button>
              )}
            </>
          )}
          <Button variant="outline" asChild>
            <Link href={href}>
              {t("Open details", "Xem chi tiết")}
              <ArrowUpRight />
            </Link>
          </Button>
        </div>
      </div>
      <Modal
        open={decision !== null}
        onClose={close}
        title={(accept ? t("Approve ", "Phê duyệt ") : t("Reject ", "Từ chối ")) + item.id + "?"}
        description={heading + " · v" + item.version + " · " + wh?.name}
        footer={
          <>
            <Button variant="outline" onClick={close} disabled={pending}>
              {t("Cancel", "Hủy")}
            </Button>
            <Button
              variant={accept ? "approve" : "destructive"}
              disabled={pending || (!accept && !reason.trim())}
              onClick={commit}
            >
              {accept ? t("Confirm approval", "Xác nhận duyệt") : t("Confirm rejection", "Xác nhận từ chối")}
            </Button>
          </>
        }
      >
        <div className="stack">
          <div className="notice">
            {w.name} · {supplier?.name ?? lot?.lot}
          </div>
          {order?.lines.map((l) => (
            <div className="between" key={l.sku}>
              <div>
                {productAt(w, l.sku, l.skuVersion)?.name ?? l.sku}
                <small className="muted block">
                  {l.sku} · v{l.skuVersion}
                </small>
              </div>
              <b>
                {l.qty} × {money(l.price)}
              </b>
            </div>
          ))}
          {order && (
            <div className="between muted">
              {t("Tax", "Thuế")}
              <span>{money(order.tax)}</span>
            </div>
          )}
          <div className="between">
            <b>{t("Total impact", "Tổng tác động")}</b>
            <h3>{amount}</h3>
          </div>
          {order ? (
            <label className="field">
              {accept ? t("Note (optional)", "Ghi chú (tùy chọn)") : t("Reason for rejection", "Lý do từ chối")}
              <textarea
                required={!accept}
                maxLength={500}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </label>
          ) : (
            <p>{item.reason}</p>
          )}
        </div>
      </Modal>
    </article>
  )
}
export default function Approvals() {
  const { w, t } = useApp()
  const params = useSearchParams()
  const [now] = useState(() => Date.now())
  const [query, setQuery] = useState(params.get("q") ?? "")
  const [tab, setTab] = useState(params.get("status") ?? "SUBMITTED")
  const [sort, setSort] = useState("old")
  const [branch, setBranch] = useState("")
  const [filter, setFilter] = useState(false)
  const items: Item[] = [
    ...w.orders.filter(
      (o) =>
        ["SUBMITTED", "REJECTED", "APPROVED"].includes(o.status) || (o.decidedBy && o.status !== "CANCELLED"),
    ),
    ...w.stock,
  ]
  const tabs = [
    ["SUBMITTED", t("Pending", "Chờ duyệt")],
    ["APPROVED", t("Approved", "Đã duyệt")],
    ["REJECTED", t("Rejected", "Từ chối")],
    ["all", t("All", "Tất cả")],
  ].map(([value, label]) => ({
    value,
    label,
    count: items.filter((i) => value === "all" || value === state(i)).length,
  }))
  const rows = items
    .filter((i) => {
      const wh = "lines" in i ? i.warehouse : w.lots.find((l) => l.id === i.lotId)?.warehouse
      const term = [
        i.id,
        title(i, t),
        w.members.find((m) => m.id === i.author)?.name,
        w.warehouses.find((h) => h.id === wh)?.name,
        "lines" in i ? w.suppliers.find((s) => s.id === i.supplier)?.name : i.reason,
      ].join(" ")
      return (
        (!branch || branch === wh) &&
        (tab === "all" || tab === state(i)) &&
        term.toLowerCase().includes(query.trim().toLowerCase())
      )
    })
    .sort((a, b) =>
      sort === "high"
        ? ("lines" in b ? b.total : 0) - ("lines" in a ? a.total : 0)
        : (sort === "old" ? 1 : -1) * submitted(a).localeCompare(submitted(b)),
    )
  return (
    <>
      <PageHeader
        title={t("Approvals", "Phê duyệt")}
        subtitle={t(
          "Review purchase orders, stock adjustments and returns.",
          "Xem xét đơn mua hàng, điều chỉnh kho và trả hàng.",
        )}
      />
      <Tabs
        value={tab}
        onChange={(v) => {
          setTab(v)
          window.history.replaceState(null, "", "?status=" + v)
        }}
        items={tabs}
      />
      <Summary items={items} />
      <div className="toolbar ap-toolbar">
        <Search value={query} onChange={setQuery} placeholder={t("Search approvals…", "Tìm yêu cầu…")} />
        <div>
          <ArrowDownWideNarrow size={16} />
          <select
            aria-label={t("Sort approvals", "Sắp xếp")}
            value={sort}
            onChange={(e) => setSort(e.target.value)}
          >
            <option value="old">{t("Oldest first", "Cũ nhất")}</option>
            <option value="new">{t("Newest first", "Mới nhất")}</option>
            <option value="high">{t("Highest value", "Giá trị cao")}</option>
          </select>
        </div>
        <Button variant="outline" aria-expanded={filter} onClick={() => setFilter(!filter)}>
          <SlidersHorizontal />
          {t("Filters", "Bộ lọc")}
          {branch ? " (1)" : ""}
        </Button>
        {filter && (
          <select aria-label={t("Warehouse", "Kho")} value={branch} onChange={(e) => setBranch(e.target.value)}>
            <option value="">{t("All warehouses", "Tất cả kho")}</option>
            {w.warehouses.map((h) => (
              <option key={h.id} value={h.id}>
                {h.name}
              </option>
            ))}
          </select>
        )}
        <small className="muted" aria-live="polite">
          {rows.length} {t("requests", "yêu cầu")}
        </small>
      </div>
      <div className="stack">
        {rows.map((item) => (
          <ApprovalCard key={item.id + "-" + item.version} item={item} now={now} />
        ))}
        {!rows.length && (
          <Empty
            title={
              query || branch
                ? t("No matching requests", "Không có yêu cầu phù hợp")
                : tab === "SUBMITTED"
                  ? t("No pending approvals", "Không có yêu cầu chờ duyệt")
                  : t("No decisions yet", "Chưa có quyết định")
            }
          >
            {(query || branch) && (
              <Button
                variant="outline"
                onClick={() => {
                  setBranch("")
                  setQuery("")
                }}
              >
                {t("Reset filters", "Đặt lại bộ lọc")}
              </Button>
            )}
          </Empty>
        )}
      </div>
    </>
  )
}
