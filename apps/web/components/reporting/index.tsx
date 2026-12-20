"use client"

import Link from "next/link"
import { useState, type ReactNode } from "react"
import {
  AlertTriangle,
  Boxes,
  ChevronsRight,
  ClipboardCheck,
  FileText,
  ListChecks,
  PackageCheck,
  ShoppingBag,
} from "lucide-react"
import { Results, useList, useResource } from "@/components/catalog/api"
import { Grid } from "@/components/catalog/shared"
import {
  ProportionalBar,
  StageProgressBar,
  StatusDonut,
  bigintPercent,
  ratioPercent,
} from "@/components/charts"
import { servicePage } from "@/components/nav"
import { Badge, Button, Empty, PageHeader } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { AIQualityReport, Audit, DashboardSummary, ProcurementReport } from "@/lib/core.generated"
import { formatVnd } from "@/lib/design/money"
import { Impact } from "./impact"
import { Exports } from "./exports"
import { OrderFields } from "./fields"
import "../catalog/catalog.css"
import "../charts/charts.css"
import "./reporting.css"

type Metric = [label: string, value: number | string, href?: string]

export default function Reporting() {
  const { path, w, t } = useApp()
  const [, section, page, extra] = path.split("/")
  if (!servicePage(section, w.permissions)) return <Empty title={t("Access restricted", "Không có quyền truy cập")} />
  if (section === "dashboard" && !page) return <Dashboard />
  if (section === "exports" && !page) return <Exports />
  if (section === "audit" && !page) return <AuditLog />
  if (section === "reports" && !extra && (!page || page === "procurement" || page === "ai-quality")) {
    return <Reports requested={page} />
  }
  return <Empty title={t("Page not found", "Không tìm thấy trang")} />
}

function Metrics({ rows }: { rows: Metric[] }) {
  const { locale } = useApp()
  const number = new Intl.NumberFormat(locale === "vi" ? "vi-VN" : "en")
  return (
    <dl className="report-metrics">
      {rows.map(([label, value, href]) => (
        <div className="panel" key={label}>
          <dt>{href ? <Link href={href} className="link">{label}</Link> : label}</dt>
          <dd>{typeof value === "number" ? number.format(value) : value}</dd>
        </div>
      ))}
    </dl>
  )
}

function safeBigInt(value: string | undefined): bigint {
  try {
    return BigInt(value ?? "0")
  } catch {
    return 0n
  }
}

function scaledWeights(parts: bigint[]): number[] {
  const positive = parts.map((v) => (v > 0n ? v : 0n))
  const total = positive.reduce((sum, v) => sum + v, 0n)
  if (total <= 0n) return parts.map(() => 0)
  return positive.map((v) => {
    if (v <= 0n) return 0
    return Math.max(1, Number((v * 1000n) / total))
  })
}

function Dashboard() {
  const { t, date, w, actor, locale } = useApp()
  const report = useResource<DashboardSummary>("dashboard", {}, true, 30_000)
  const data = report.data?.data
  const number = new Intl.NumberFormat(locale === "vi" ? "vi-VN" : "en-US")

  const kpis: {
    key: string
    label: string
    count: number
    icon: ReactNode
    href?: string
    alert?: boolean
  }[] = data
    ? [
        {
          key: "documents",
          label: t("Documents received", "Chứng từ đã nhận"),
          count: data.documentsReceived,
          icon: <FileText aria-hidden="true" />,
          href: servicePage("documents", w.permissions, actor.roles) ? "/documents" : undefined,
        },
        {
          key: "purchase-orders",
          label: t("Open purchase orders", "Đơn mua đang xử lý"),
          count: data.openPurchaseOrders,
          icon: <ShoppingBag aria-hidden="true" />,
          href: servicePage("purchase-orders", w.permissions, actor.roles) ? "/purchase-orders" : undefined,
        },
        {
          key: "receipts",
          label: t("Posted receipts", "Phiếu nhập đã ghi sổ"),
          count: data.postedReceipts,
          icon: <PackageCheck aria-hidden="true" />,
          href: servicePage("receipts", w.permissions, actor.roles) ? "/receipts" : undefined,
        },
        {
          key: "invoices",
          label: t("Invoice exceptions", "Hóa đơn có sai lệch"),
          count: data.invoiceExceptions,
          icon: <AlertTriangle aria-hidden="true" />,
          href: servicePage("invoices", w.permissions, actor.roles) ? "/invoices" : undefined,
          alert: data.invoiceExceptions > 0,
        },
      ]
    : []

  const queueItems: {
    key: string
    label: string
    count: number
    icon: ReactNode
    href?: string
    tone: "warning" | "danger" | "neutral"
    chartTone: "olive" | "lavender" | "peach" | "yellow"
  }[] = data
    ? [
        {
          key: "approvals",
          label: t("Awaiting approval", "Chờ phê duyệt"),
          count: data.purchaseOrdersAwaitingApproval,
          icon: <ClipboardCheck size={16} aria-hidden="true" />,
          href: servicePage("approvals", w.permissions, actor.roles) ? "/approvals" : undefined,
          tone: data.purchaseOrdersAwaitingApproval > 0 ? "warning" : "neutral",
          chartTone: "olive",
        },
        {
          key: "review",
          label: t("Rows awaiting review", "Dòng chờ xem xét"),
          count: data.reviewBacklog,
          icon: <ListChecks size={16} aria-hidden="true" />,
          href: servicePage("review", w.permissions, actor.roles) ? "/review" : undefined,
          tone: data.reviewBacklog > 0 ? "warning" : "neutral",
          chartTone: "lavender",
        },
        {
          key: "invoices",
          label: t("Invoice exceptions", "Hóa đơn có sai lệch"),
          count: data.invoiceExceptions,
          icon: <AlertTriangle size={16} aria-hidden="true" />,
          href: servicePage("invoices", w.permissions, actor.roles) ? "/invoices" : undefined,
          tone: data.invoiceExceptions > 0 ? "danger" : "neutral",
          chartTone: "peach",
        },
        {
          key: "inventory",
          label: t("Lots expiring within 30 days", "Lô hết hạn trong 30 ngày"),
          count: data.nearExpiryLots,
          icon: <Boxes size={16} aria-hidden="true" />,
          href: servicePage("inventory", w.permissions, actor.roles) ? "/inventory" : undefined,
          tone: data.nearExpiryLots > 0 ? "warning" : "neutral",
          chartTone: "yellow",
        },
      ]
    : []

  const totalActionItems = queueItems.reduce((sum, item) => sum + item.count, 0)

  return (
    <>
      <PageHeader
        title={t("Dashboard", "Tổng quan")}
        subtitle={t("Live operational queues and document, procurement, and inventory status.", "Hàng đợi vận hành trực tiếp theo chứng từ, mua hàng và tồn kho.")}
      />
      <Results query={report}>
        {data && (
          <div className="stack">
            <div className="report-kpi-grid">
              {kpis.map((item) => {
                const body = (
                  <>
                    <div className="report-kpi-head">
                      <span>{item.label}</span>
                      <span className="report-kpi-icon">{item.icon}</span>
                    </div>
                    <strong className="report-kpi-val">{number.format(item.count)}</strong>
                  </>
                )
                const cls = "panel report-kpi" + (item.alert ? " report-kpi-alert" : "")
                return item.href ? (
                  <Link className={cls} key={item.key} href={item.href}>
                    {body}
                  </Link>
                ) : (
                  <div className={cls} key={item.key}>
                    {body}
                  </div>
                )
              })}
            </div>

            <div className="report-bento">
              <section className="panel stack">
                <div className="between">
                  <h2>{t("Action queue", "Hàng đợi cần xử lý")}</h2>
                  <Badge tone={totalActionItems > 0 ? "warning" : "neutral"}>
                    {number.format(totalActionItems)} {t("items", "mục")}
                  </Badge>
                </div>
                <div className="report-queue-list">
                  {queueItems.map((item) => {
                    const inner = (
                      <>
                        <span className="report-kpi-icon">{item.icon}</span>
                        <span>{item.label}</span>
                        <Badge tone={item.tone}>{number.format(item.count)}</Badge>
                        {item.href ? <ChevronsRight size={16} aria-hidden="true" /> : <span />}
                      </>
                    )
                    return item.href ? (
                      <Link className="report-queue-row" key={item.key} href={item.href}>
                        {inner}
                      </Link>
                    ) : (
                      <div className="report-queue-row" key={item.key}>
                        {inner}
                      </div>
                    )
                  })}
                </div>
              </section>

              <section className="panel stack">
                <div className="between">
                  <h2>{t("Action queue distribution", "Phân bố hạng mục cần xử lý")}</h2>
                  <span className="small muted numeric">
                    {number.format(totalActionItems)} {t("total", "tổng")}
                  </span>
                </div>
                <ProportionalBar
                  label={t("Action queue distribution", "Phân bố hạng mục cần xử lý")}
                  locale={locale}
                  emptyLabel={t("No pending items", "Không có mục tồn đọng")}
                  segments={queueItems.map((item) => ({
                    key: item.key,
                    label: item.label,
                    value: item.count,
                    tone: item.chartTone,
                  }))}
                />
              </section>
            </div>

            <p className="muted small">
              {t("Updated", "Cập nhật")} {date(data.asOf)}
            </p>
          </div>
        )}
      </Results>
    </>
  )
}

function Reports({ requested }: { requested: string | undefined }) {
  const { t, w } = useApp()
  const procurement = !!w.permissions?.includes("report.procurement.read")
  const ai = !!w.permissions?.includes("report.ai.read")
  const active = requested || (procurement ? "procurement" : "ai-quality")
  return (
    <>
      <PageHeader title={t("Reports", "Báo cáo")} />
      <nav className="report-nav" aria-label={t("Report types", "Loại báo cáo")}>
        {procurement && (
          <Link aria-current={active === "procurement" ? "page" : undefined} href="/reports/procurement">
            {t("Procurement", "Mua hàng")}
          </Link>
        )}
        {ai && (
          <Link aria-current={active === "ai-quality" ? "page" : undefined} href="/reports/ai-quality">
            {t("AI quality", "Chất lượng AI")}
          </Link>
        )}
      </nav>
      {active === "procurement" && procurement ? (
        <Procurement />
      ) : active === "ai-quality" && ai ? (
        <AIQuality />
      ) : (
        <Empty title={t("Access restricted", "Không có quyền truy cập")} />
      )}
    </>
  )
}

function ReportFilters({ procurement, apply }: { procurement?: boolean; apply: (filters: Record<string, string>) => void }) {
  const { t } = useApp()
  return (
    <form
      className="report-filters panel"
      onSubmit={(event) => {
        event.preventDefault()
        const values = new FormData(event.currentTarget)
        apply(Object.fromEntries([...values].map(([name, value]) => [name, String(value)])))
      }}
      onReset={() => apply({})}
    >
      <label className="field">
        {t("Start date (UTC)", "Từ ngày (UTC)")}
        <input type="date" name="startDate" min="1970-01-01" max="9999-12-31" />
      </label>
      <label className="field">
        {t("End date (UTC)", "Đến ngày (UTC)")}
        <input type="date" name="endDate" min="1970-01-01" max="9999-12-31" />
      </label>
      {procurement && <OrderFields />}
      <div className="row">
        <Button type="submit">{t("Apply filters", "Áp dụng bộ lọc")}</Button>
        <Button type="reset" variant="outline">
          {t("Reset", "Đặt lại")}
        </Button>
      </div>
    </form>
  )
}

function Procurement() {
  const { t, locale } = useApp()
  const [filters, apply] = useState<Record<string, string>>({})
  const report = useResource<ProcurementReport>("reports/procurement", filters)
  const data = report.data?.data
  const committedPct = data && safeBigInt(data.committedVnd) > 0n ? 100 : null
  const receivedPct = data ? bigintPercent(data.acceptedMerchandiseNetVnd, data.committedVnd) : null
  const invoicedPct = data ? bigintPercent(data.invoicedVnd, data.committedVnd) : null

  return (
    <section className="report-section" aria-labelledby="procurement-report">
      <h2 id="procurement-report">{t("Procurement activity", "Hoạt động mua hàng")}</h2>
      <ReportFilters procurement apply={apply} />
      <div className="row report-actions">
        <Button variant="outline" asChild>
          <Link href={{ pathname: "/exports", query: { ...filters, startDate: data?.startDate, endDate: data?.endDate } }}>
            {t("Export purchase orders", "Xuất đơn mua hàng")}
          </Link>
        </Button>
        <Button variant="outline" onClick={() => window.print()} disabled={!data}>
          {t("Print summary", "In tóm tắt")}
        </Button>
      </div>
      <Results query={report}>
        {data && (
          <>
            <p className="report-print-label">
              {t("SIMULATION · Synthetic procurement data", "MÔ PHỎNG · Dữ liệu mua hàng tổng hợp")}
            </p>
            <Period start={data.startDate} end={data.endDate} />
            <div className="report-bento">
              <section className="panel stack">
                <h3>{t("Procurement value progression", "Tiến độ giá trị mua hàng")}</h3>
                <StageProgressBar
                  label={t("Committed value", "Giá trị cam kết")}
                  valueText={formatVnd(data.committedVnd, locale)}
                  percent={committedPct}
                  tone="olive"
                  meta={t("Baseline scope", "Mốc cam kết")}
                />
                <StageProgressBar
                  label={t("Accepted goods at PO prices", "Hàng đã nhận theo giá đơn mua")}
                  valueText={formatVnd(data.acceptedMerchandiseNetVnd, locale)}
                  percent={receivedPct}
                  tone="lavender"
                  meta={t("vs committed", "so với cam kết")}
                />
                <StageProgressBar
                  label={t("Accepted invoice value", "Giá trị hóa đơn đã chấp nhận")}
                  valueText={formatVnd(data.invoicedVnd, locale)}
                  percent={invoicedPct}
                  tone="yellow"
                  meta={t("vs committed", "so với cam kết")}
                />
              </section>
              <section className="panel stack">
                <h3>{t("Order & invoice health", "Tình trạng đơn hàng & hóa đơn")}</h3>
                <ProportionalBar
                  label={t("Order status", "Trạng thái đơn mua")}
                  locale={locale}
                  emptyLabel={t("No orders in this period", "Chưa có đơn hàng trong kỳ")}
                  segments={[
                    {
                      key: "open",
                      label: t("Open orders", "Đơn đang xử lý"),
                      value: data.openOrders,
                      tone: "olive",
                    },
                    {
                      key: "closed",
                      label: t("Closed / other", "Đóng / khác"),
                      value: Math.max(0, data.orders - data.openOrders),
                      tone: "cream",
                    },
                  ]}
                />
                <ProportionalBar
                  label={t("Invoice status", "Trạng thái hóa đơn")}
                  locale={locale}
                  emptyLabel={t("No invoices in this period", "Chưa có hóa đơn trong kỳ")}
                  segments={[
                    {
                      key: "accepted",
                      label: t("Accepted invoices", "Hóa đơn đã chấp nhận"),
                      value: data.acceptedInvoices,
                      tone: "olive",
                    },
                    {
                      key: "exceptions",
                      label: t("Invoice exceptions", "Hóa đơn có sai lệch"),
                      value: data.exceptions,
                      tone: "peach",
                    },
                  ]}
                />
              </section>
            </div>
            <Metrics
              rows={[
                [t("Orders created", "Đơn hàng đã tạo"), data.orders],
                [t("Open orders", "Đơn đang xử lý"), data.openOrders],
                [t("Committed value", "Giá trị cam kết"), formatVnd(data.committedVnd, locale)],
                [t("Posted receipts", "Phiếu nhập đã ghi sổ"), data.postedReceipts],
                [t("Received packs", "Số hộp đã nhận"), data.receivedPacks],
                [t("Accepted goods at PO prices", "Hàng đã nhận theo giá đơn mua"), formatVnd(data.acceptedMerchandiseNetVnd, locale)],
                [t("Accepted invoices", "Hóa đơn đã chấp nhận"), data.acceptedInvoices],
                [t("Accepted invoice value", "Giá trị hóa đơn đã chấp nhận"), formatVnd(data.invoicedVnd, locale)],
                [t("Invoice exceptions", "Hóa đơn có sai lệch"), data.exceptions],
              ]}
            />
          </>
        )}
      </Results>
    </section>
  )
}

function AIQuality() {
  const { t, locale } = useApp()
  const [filters, apply] = useState<Record<string, string>>({})
  const report = useResource<AIQualityReport>("reports/ai-quality", filters)
  const data = report.data?.data
  const number = new Intl.NumberFormat(locale === "vi" ? "vi-VN" : "en-US")

  const otherDecisions = data ? Math.max(0, data.currentMatchDecisions - data.autoMatched - data.humanReview) : 0
  const autoPct = data ? ratioPercent(data.autoMatched, data.currentMatchDecisions) : null
  const inBig = safeBigInt(data?.inputTokens)
  const outBig = safeBigInt(data?.outputTokens)
  const [inWeight, outWeight] = scaledWeights([inBig, outBig])

  return (
    <section className="report-section" aria-labelledby="ai-quality-report">
      <h2 id="ai-quality-report">{t("Operational AI metrics", "Chỉ số AI vận hành")}</h2>
      <ReportFilters apply={apply} />
      <Results query={report}>
        {data && (
          <>
            <Period start={data.startDate} end={data.endDate} />
            <Impact filters={filters} />
            <div className="report-bento">
              <section className="panel stack">
                <h3>{t("Match decision split", "Phân bố quyết định đối sánh")}</h3>
                <StatusDonut
                  centerValue={autoPct === null ? "—" : autoPct.toFixed(1) + "%"}
                  centerLabel={t("Auto matched", "Tự động")}
                  emptyLabel={t("No decisions", "Chưa có dữ liệu")}
                  segments={[
                    {
                      key: "auto",
                      label: t("Automatically matched", "Đối sánh tự động"),
                      count: data.autoMatched,
                      tone: 0,
                    },
                    {
                      key: "review",
                      label: t("Needs human review", "Cần người xem xét"),
                      count: data.humanReview,
                      tone: 3,
                    },
                    ...(otherDecisions > 0
                      ? [
                          {
                            key: "other",
                            label: t("Other decisions", "Quyết định khác"),
                            count: otherDecisions,
                            tone: 1 as const,
                          },
                        ]
                      : []),
                  ]}
                />
                <p className="small muted">
                  {t(
                    "Operational decision split across current rows; not calibrated model precision.",
                    "Phân bố quyết định vận hành trên dữ liệu hiện tại, không phải độ chính xác đã hiệu chuẩn.",
                  )}
                </p>
              </section>
              <section className="panel stack">
                <h3>{t("Token & provider telemetry", "Token & hiệu năng gọi mô hình")}</h3>
                <ProportionalBar
                  label={t("Token split", "Phân bố token")}
                  locale={locale}
                  emptyLabel={t("No provider token usage recorded", "Chưa ghi nhận lượt sử dụng token")}
                  segments={[
                    {
                      key: "input",
                      label: t("Input tokens", "Token đầu vào"),
                      value: inWeight,
                      weight: inWeight,
                      displayValue: number.format(inBig),
                      tone: "olive",
                    },
                    {
                      key: "output",
                      label: t("Output tokens", "Token đầu ra"),
                      value: outWeight,
                      weight: outWeight,
                      displayValue: number.format(outBig),
                      tone: "lavender",
                    },
                  ]}
                />
                <div className="report-telemetry">
                  <div className="report-telemetry-item">
                    <span className="small muted">{t("Provider calls", "Lượt gọi NCC")}</span>
                    <strong>{number.format(data.aiCalls)}</strong>
                  </div>
                  <div className="report-telemetry-item">
                    <span className="small muted">{t("Estimated cost (µUSD)", "Chi phí (µUSD)")}</span>
                    <strong>{number.format(safeBigInt(data.estimatedCostMicroUsd))}</strong>
                  </div>
                  <div className="report-telemetry-item">
                    <span className="small muted">{t("p95 latency (ms)", "Độ trễ p95 (ms)")}</span>
                    <strong>{data.p95ProviderLatencyMs ?? "—"}</strong>
                  </div>
                </div>
              </section>
            </div>
            <Metrics
              rows={[
                [t("Documents", "Chứng từ"), data.documents],
                [t("Current match decisions", "Quyết định đối sánh hiện tại"), data.currentMatchDecisions],
                [t("Automatically matched", "Đối sánh tự động"), data.autoMatched],
                [t("Needs human review", "Cần người xem xét"), data.humanReview],
                [t("Provider calls", "Lượt gọi nhà cung cấp"), data.aiCalls],
                [t("Input tokens", "Token đầu vào"), data.inputTokens],
                [t("Output tokens", "Token đầu ra"), data.outputTokens],
                [t("Estimated cost (µUSD)", "Chi phí ước tính (µUSD)"), data.estimatedCostMicroUsd],
                [t("Provider p95 latency (ms)", "Độ trễ p95 nhà cung cấp (ms)"), data.p95ProviderLatencyMs ?? "—"],
              ]}
            />
          </>
        )}
      </Results>
    </section>
  )
}

function Period({ start, end }: { start: string; end: string }) {
  const { t } = useApp()
  return (
    <p className="muted small">
      {t("Reporting period", "Kỳ báo cáo")} <time dateTime={start}>{start}</time> – <time dateTime={end}>{end}</time> (UTC)
    </p>
  )
}

function AuditLog() {
  const { t } = useApp()
  const [filters, apply] = useState({ q: "", action: "" })
  return (
    <>
      <PageHeader title={t("Audit log", "Nhật ký kiểm toán")} />
      <form
        className="report-filters panel"
        onSubmit={(event) => {
          event.preventDefault()
          const values = new FormData(event.currentTarget)
          apply({ q: String(values.get("q")).trim(), action: String(values.get("action")).trim() })
        }}
        onReset={() => apply({ q: "", action: "" })}
      >
        <label className="field">
          {t("Request, trace, record or actor", "Yêu cầu, mã truy vết, bản ghi hoặc người thực hiện")}
          <input name="q" type="search" maxLength={160} />
        </label>
        <label className="field">
          {t("Exact action", "Tên hành động chính xác")}
          <input name="action" maxLength={160} />
        </label>
        <div className="actions">
          <Button type="submit">{t("Apply filters", "Áp dụng bộ lọc")}</Button>
          <Button type="reset" variant="outline">
            {t("Clear filters", "Xóa bộ lọc")}
          </Button>
        </div>
      </form>
      <AuditResults key={JSON.stringify(filters)} filters={filters} />
    </>
  )
}

function AuditResults({ filters }: { filters: { q: string; action: string } }) {
  const { t, date } = useApp()
  const log = useList<Audit>("audit-events", filters)
  return (
    <>
      <div className="row">
        <Button variant="outline" disabled={log.isFetching} onClick={() => void log.refetch()}>
          {t("Refresh", "Làm mới")}
        </Button>
      </div>
      <Results query={log}>
        <Grid
          name={t("Audit events", "Sự kiện kiểm toán")}
          rows={log.rows}
          identify={(item) => item.id}
          columns={[
            [t("Time", "Thời gian"), (item) => <time dateTime={item.createdAt}>{date(item.createdAt)}</time>],
            [t("Action", "Hành động"), (item) => item.action],
            [
              t("Record", "Bản ghi"),
              (item) => (
                <>
                  {item.entity} <code>{item.entityId}</code>
                </>
              ),
            ],
            [t("Actor", "Người thực hiện"), (item) => <code>{item.actorId}</code>],
            [t("Reason", "Lý do"), (item) => item.reason || "—"],
            [
              t("Request", "Yêu cầu"),
              (item) => (
                <details>
                  <summary>
                    <code>{item.requestId}</code>
                  </summary>
                  <p>
                    {t("Version", "Phiên bản")} {item.version}
                  </p>
                  <p>
                    Trace <code>{item.traceId}</code>
                  </p>
                </details>
              ),
            ],
          ]}
        />
        {log.pager}
      </Results>
    </>
  )
}
