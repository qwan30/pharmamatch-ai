import { useState, type ReactNode } from "react"
import Link from "next/link"
import {
  ArrowUpRight,
  Boxes,
  CalendarDays,
  ChevronsRight,
  ClipboardCheck,
  FileCheck2,
  FileUp,
  FolderOpen,
  ListChecks,
  PackageOpen,
  ReceiptText,
  ShieldAlert,
  ShoppingBag,
  TimerReset,
} from "lucide-react"
import { useApp } from "@/lib/app"
import { allowed } from "@/lib/navigation"
import { StageProgressBar, bigintPercent, type ProgressTone } from "@/components/charts"
import { Badge, Button, Empty, PageHeader, Status } from "@/components/ui"
import { available, today, accepted, totals } from "@/features/purchasing/calculations"
import { isCommitted, isOpen, within } from "./reports"
import "@/components/charts/charts.css"

type Measure = {
  label: string
  value: ReactNode
  detail?: string
  icon?: ReactNode
  href?: string
  tone?: "warning" | "danger"
}
export function Metrics({ items }: { items: Measure[] }) {
  return (
    <div className="ins-metrics">
      {items.map(({ label, value, detail, icon, href, tone }) => {
        const cls = "panel ins-metric" + (tone ? " ins-metric-" + tone : "")
        const content = (
          <>
            <div className="between muted">
              <span>{label}</span>
              {icon ?? (href ? <ArrowUpRight size={17} /> : null)}
            </div>
            <strong className="numeric">{value}</strong>
            {detail && <span className="small muted">{detail}</span>}
          </>
        )
        return href ? (
          <Link key={label} className={cls} href={href}>
            {content}
          </Link>
        ) : (
          <div key={label} className={cls}>
            {content}
          </div>
        )
      })}
    </div>
  )
}

export function Allocation({ rows }: { rows: { label: ReactNode; count: number; tone: string; key: string }[] }) {
  const total = rows.reduce((n, row) => n + row.count, 0)
  return (
    <>
      <div className="ins-bar" aria-hidden="true">
        {rows.map((r) => (
          <span className={"ins-fill " + r.tone} key={r.key} style={{ flexGrow: r.count }} />
        ))}
      </div>
      <div>
        {rows.map((r) => (
          <div className="between ins-stat" key={r.key}>
            <div className="row">
              <span className={"ins-swatch ins-fill " + r.tone} />
              {r.label}
            </div>
            <div className="row numeric">
              <strong>{r.count}</strong>
              <span className="small muted">{total ? ((100 * r.count) / total).toFixed(1) + "%" : "—"}</span>
            </div>
          </div>
        ))}
      </div>
    </>
  )
}
export function Dashboard() {
  const { actor, w, t, date, money } = useApp()
  const [days, setDays] = useState("30")
  const since = days ? today(1 - Number(days)) : ""
  const inRange = ({ created }: { created: string }) => within(created, since, today())
  const may = (path: string) => allowed(actor, path)
  const documents = w.documents.filter(inRange)
  const processed = documents.filter((d) => ["READY", "NEEDS_REVIEW", "APPLIED"].includes(d.status))
  const rows = processed.flatMap((d) => d.rows)
  const automatic = rows.filter((r) => r.status === "AUTO_MATCHED").length
  const orders = w.orders.filter(inRange)
  const open = orders.filter(isOpen)
  const pending = orders.filter((o) => o.status === "SUBMITTED" && o.author !== actor.id)
  const items = w.lots.filter((l) => l.units > 0)
  const alerts = items.filter((l) => l.expiry <= today(30) || !available(l))
  const backlog = rows.filter((r) => ["REJECTED_CONFLICT", "NEEDS_REVIEW", "UNMATCHED"].includes(r.status))
  const exceptions = w.invoices.filter((i) => i.status === "EXCEPTION" && inRange(i))
  const docAccess = may("/documents"),
    orderAccess = may("/purchase-orders"),
    stockAccess = may("/inventory")
  const n = (value: number, total: number) => value + " / " + total
  const metrics: Measure[] = []
  if (docAccess) {
    metrics.push({
      label: t("Processed documents", "Tài liệu đã xử lý"),
      value: n(processed.length, documents.length),
      detail: t("Of all uploads", "Trên tổng số đã tải lên"),
      icon: <FileCheck2 />,
      href: "/documents",
    })
    metrics.push({
      label: t("Automatic matches", "Tự động ghép khớp"),
      value: rows.length ? ((100 * automatic) / rows.length).toFixed(1) + "%" : "—",
      detail: n(automatic, rows.length) + " " + t("processed rows", "dòng đã xử lý"),
      icon: <ListChecks />,
      href: "/documents",
    })
  }
  if (orderAccess)
    metrics.push({
      label: t("Open orders", "Đơn đang mở"),
      value: n(open.length, orders.length),
      detail: t("Submitted through received", "Từ chờ duyệt đến đã nhận"),
      icon: <ShoppingBag />,
      href: "/purchase-orders",
    })
  if (stockAccess)
    metrics.push({
      label: t("Stock alerts", "Cảnh báo tồn kho"),
      value: n(alerts.length, items.length),
      detail: t("Lots on hold or expiring in 30 days", "Lô cách ly hoặc hết hạn trong 30 ngày"),
      icon: <ShieldAlert />,
      href: "/inventory/lots",
      tone: alerts.length > 0 ? "warning" : undefined,
    })
  if (!metrics.length) {
    if (may("/catalog"))
      metrics.push(
        {
          label: t("Active SKUs", "SKU đang hoạt động"),
          value: w.products.filter((p) => p.active).length,
          href: "/catalog",
        },
        {
          label: t("Active suppliers", "Nhà cung cấp hoạt động"),
          value: w.suppliers.filter((s) => s.active).length,
          href: "/suppliers",
        },
      )
    if (may("/operations/jobs"))
      metrics.push({
        label: t("Failed jobs", "Tác vụ lỗi"),
        value: documents.filter((d) => d.status === "FAILED").length,
        href: "/operations/jobs",
      })
    if (may("/audit"))
      metrics.push({
        label: t("Recorded actions", "Thao tác đã ghi nhận"),
        value: w.audit.filter((a) => within(a.time, since, today())).length,
        href: "/audit",
      })
  }
  const queue: Measure[] = []
  if (may("/review"))
    queue.push({
      label: t("Rows awaiting review", "Dòng chờ xem xét"),
      icon: <ClipboardCheck />,
      value: backlog.length,
      href: "/review",
    })
  if (may("/approvals"))
    queue.push({
      label: t("Orders awaiting approval", "Đơn chờ phê duyệt"),
      value: pending.length,
      icon: <ListChecks />,
      href: "/approvals",
    })
  if (may("/receipts"))
    queue.push({
      label: t("Orders awaiting delivery", "Đơn chờ giao hàng"),
      value: open.filter((o) => ["DISPATCHED", "PARTIALLY_RECEIVED"].includes(o.status)).length,
      icon: <PackageOpen />,
      href: "/receipts",
    })
  if (may("/invoices"))
    queue.push({
      label: t("Invoice exceptions", "Hóa đơn chênh lệch"),
      value: exceptions.length,
      icon: <ReceiptText />,
      href: "/invoices",
    })
  if (may("/operations/jobs"))
    queue.push({
      label: t("Failed document jobs", "Tác vụ tài liệu lỗi"),
      value: documents.filter((d) => d.status === "FAILED").length,
      icon: <TimerReset />,
      href: "/operations/jobs",
    })
  if (may("/offers") && !orderAccess)
    queue.push({
      label: t("Expired offers", "Báo giá hết hạn"),
      value: w.offers.filter((o) => o.until < today()).length,
      icon: <FolderOpen />,
      href: "/offers",
    })
  const recent = [
    ...(orderAccess
      ? orders.map((o) => ({
          id: o.id,
          title: o.title,
          href: "/purchase-orders/" + o.id,
          status: o.status,
          at: o.created,
        }))
      : []),
    ...(docAccess
      ? documents.map((d) => ({
          id: d.id,
          title: d.name,
          href: "/documents/" + d.id,
          status: d.status,
          at: d.created,
        }))
      : []),
    ...(!orderAccess && !docAccess && may("/audit")
      ? w.audit
          .filter((a) => within(a.time, since, today()))
          .map((a) => ({ id: a.id, title: a.target, href: "/audit", status: a.action, at: a.time }))
      : []),
  ]
    .sort((a, b) => b.at.localeCompare(a.at))
    .slice(0, 6)
  const spend = orders.filter(isCommitted)
  const orderIds = new Set(spend.map((o) => o.id))
  const gross = spend.reduce((sum, o) => sum + o.total, 0)
  const received = spend.reduce(
    (sum, o) => sum + totals(o.lines.map((line) => ({ qty: accepted(w, o, line), price: line.price }))).total,
    0,
  )
  const invoiced = w.invoices
    .filter((i) => orderIds.has(i.order) && i.status === "ACCEPTED")
    .reduce((n, i) => n + i.total, 0)
  const decisions = [
    { key: "AUTO_MATCHED", label: t("Automatic", "Tự động"), tone: "olive" },
    { key: "MANUAL_MATCHED", label: t("Manual", "Thủ công"), tone: "lavender" },
    { key: "unresolved", label: t("Unresolved", "Chưa xử lý"), tone: "yellow" },
    { key: "EXCLUDED", label: t("Excluded", "Đã loại"), tone: "peach" },
  ].map((x) => ({
    ...x,
    count: x.key === "unresolved" ? backlog.length : rows.filter((r) => r.status === x.key).length,
  }))
  return (
    <>
      <PageHeader
        title={t("Dashboard", "Tổng quan")}
        subtitle={
          w.name + " · " + t("Current stock, activity by creation date", "Tồn kho hiện tại, hoạt động theo ngày tạo")
        }
      >
        <label className="row">
          <CalendarDays size={17} />
          <select
            aria-label={t("Date range", "Khoảng thời gian")}
            value={days}
            onChange={(e) => setDays(e.target.value)}
          >
            <option value="7">{t("Last 7 days", "7 ngày qua")}</option>
            <option value="30">{t("Last 30 days", "30 ngày qua")}</option>
            <option value="">{t("All dates", "Tất cả ngày")}</option>
          </select>
        </label>
        {docAccess && (
          <Button asChild>
            <Link href="/documents?upload=1">
              <FileUp />
              {t("Upload document", "Tải tài liệu lên")}
            </Link>
          </Button>
        )}
      </PageHeader>
      <Metrics items={metrics} />
      <div className="ins-pair">
        <section className="panel stack">
          <div className="between">
            <h2>{t("Work queue", "Hàng đợi công việc")}</h2>
            <Badge tone="info">{t("By role", "Theo vai trò")}</Badge>
          </div>
          <div>
            {queue.map((row) => (
              <Link className="ins-task" key={row.href} href={row.href!}>
                <span className="ins-icon">{row.icon}</span>
                <span>{row.label}</span>
                <strong className="numeric">{row.value}</strong>
                <ChevronsRight size={16} />
              </Link>
            ))}
          </div>
        </section>
        {docAccess && (
          <section className="panel stack">
            <div className="between">
              <h2>{t("Matching outcomes", "Kết quả đối sánh")}</h2>
              <span className="muted small">
                {rows.length} {t("rows", "dòng")}
              </span>
            </div>
            {rows.length ? (
              <Allocation rows={decisions} />
            ) : (
              <Empty title={t("No processed rows", "Chưa có dòng đã xử lý")} />
            )}
          </section>
        )}
      </div>
      {orderAccess && (
        <section className="panel stack">
          <div className="between">
            <h2>{t("Order value by stage", "Giá trị đơn theo giai đoạn")}</h2>
            {may("/reports") && (
              <Link className="link row" href="/reports">
                {t("Reports", "Báo cáo")}
                <ArrowUpRight size={15} />
              </Link>
            )}
          </div>
          <div className="ins-stages">
            {(
              [
                [
                  t("Committed", "Đã cam kết"),
                  gross,
                  gross > 0 ? 100 : null,
                  "olive",
                ],
                [
                  t("Received", "Đã nhận"),
                  received,
                  bigintPercent(BigInt(received), BigInt(gross)),
                  "lavender",
                ],
                ...(may("/invoices")
                  ? ([
                      [
                        t("Accepted invoices", "Hóa đơn đã chấp nhận"),
                        invoiced,
                        bigintPercent(BigInt(invoiced), BigInt(gross)),
                        "yellow",
                      ],
                    ] as [string, number, number | null, ProgressTone][])
                  : []),
              ] as [string, number, number | null, ProgressTone][]
            ).map(([label, value, pct, stageTone]) => (
              <div className="ins-stage-card" key={label}>
                <StageProgressBar
                  label={label}
                  valueText={money(Number(value))}
                  percent={pct}
                  tone={stageTone}
                />
              </div>
            ))}
          </div>
          <p className="small muted">
            {t(
              "Gross values for approved orders and later stages overlap. Received value uses accepted packs at order prices.",
              "Giá trị sau thuế của các đơn từ khi phê duyệt có thể trùng giữa các giai đoạn. Giá trị đã nhận tính theo số hộp được chấp nhận và đơn giá đặt mua.",
            )}
          </p>
        </section>
      )}
      <div className="ins-pair">
        {(docAccess || orderAccess || may("/audit")) && (
          <section className="panel stack">
            <h2>{t("Recent activity", "Hoạt động gần đây")}</h2>
            <div>
              {recent.map((r) => (
                <Link key={r.id} className="ins-list" href={r.href}>
                  <div>
                    <strong>{r.title}</strong>
                    <div className="muted small">
                      {r.id} · {date(r.at)}
                    </div>
                  </div>
                  <Status value={r.status} />
                </Link>
              ))}
              {!recent.length && (
                <p className="muted">{t("No activity for these dates.", "Chưa có hoạt động trong khoảng này.")}</p>
              )}
            </div>
          </section>
        )}
        {stockAccess && (
          <section className="panel stack">
            <div className="between">
              <h2>{t("Stock alerts", "Cảnh báo tồn kho")}</h2>
              <Button asChild size="icon" variant="ghost">
                <Link href="/inventory/lots" aria-label={t("Browse lots", "Xem các lô")}>
                  <Boxes />
                </Link>
              </Button>
            </div>
            <div>
              {alerts
                .sort((a, b) => a.expiry.localeCompare(b.expiry))
                .slice(0, 6)
                .map((l) => (
                  <Link key={l.id} href="/inventory/lots" className="ins-list">
                    <div>
                      <strong>{l.sku}</strong>
                      <div className="muted small">
                        {l.lot} · {l.warehouse}
                      </div>
                    </div>
                    {l.expiry <= today() ? (
                      <Status value="EXPIRED" />
                    ) : l.condition === "QUARANTINED" ? (
                      <Status value={l.condition} />
                    ) : (
                      <Badge tone="warning">{date(l.expiry)}</Badge>
                    )}
                  </Link>
                ))}
              {!alerts.length && <p className="muted">{t("No lots need attention.", "Không có lô cần lưu ý.")}</p>}
            </div>
          </section>
        )}
      </div>
      <div className="notice">
        {t(
          "Local simulation · No AI provider connected. Token usage and cost are unavailable.",
          "Mô phỏng cục bộ · Chưa kết nối nhà cung cấp AI. Không có dữ liệu token hoặc chi phí.",
        )}
      </div>
    </>
  )
}
