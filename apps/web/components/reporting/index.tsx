"use client"

import Link from "next/link"
import { useState } from "react"
import { Results, useList, useResource } from "@/components/catalog/api"
import { Grid } from "@/components/catalog/shared"
import { servicePage } from "@/components/nav"
import { Button, Empty, PageHeader } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { AIQualityReport, Audit, DashboardSummary, ProcurementReport } from "@/lib/core.generated"
import { formatVnd } from "@/lib/design/money"
import { Exports } from "./exports"
import { OrderFields } from "./fields"
import "../catalog/catalog.css"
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

function Dashboard() {
  const { t, date, w, actor } = useApp()
  const report = useResource<DashboardSummary>("dashboard", {}, true, 30_000)
  const data = report.data?.data
  const candidates: [nav: string, label: string, count: number][] = data ? [
    ["purchase-orders", t("Open purchase orders", "Đơn mua đang xử lý"), data.openPurchaseOrders],
    ["approvals", t("Awaiting approval", "Chờ phê duyệt"), data.purchaseOrdersAwaitingApproval],
    ["receiving", t("Posted receipts", "Phiếu nhập đã ghi sổ"), data.postedReceipts],
    ["invoices", t("Invoice exceptions", "Hóa đơn có sai lệch"), data.invoiceExceptions],
    ["review", t("Rows awaiting review", "Dòng chờ xem xét"), data.reviewBacklog],
    ["documents", t("Documents received", "Chứng từ đã nhận"), data.documentsReceived],
    ["inventory", t("Lots expiring within 30 days", "Lô hết hạn trong 30 ngày"), data.nearExpiryLots],
  ] : []
  return (
    <>
      <PageHeader title={t("Dashboard", "Tổng quan")} />
      <Results query={report}>
        {data && (
          <>
            <Metrics rows={candidates.map(([nav, label, count]) => [
              label, count, servicePage(nav, w.permissions, actor.roles) ? "/" + nav : undefined,
            ])} />
            <p className="muted small">{t("Updated", "Cập nhật")} {date(data.asOf)}</p>
          </>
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
        {procurement && <Link className="link" aria-current={active === "procurement" ? "page" : undefined} href="/reports/procurement">{t("Procurement", "Mua hàng")}</Link>}
        {ai && <Link className="link" aria-current={active === "ai-quality" ? "page" : undefined} href="/reports/ai-quality">{t("AI quality", "Chất lượng AI")}</Link>}
      </nav>
      {active === "procurement" && procurement ? <Procurement /> :
        active === "ai-quality" && ai ? <AIQuality /> : <Empty title={t("Access restricted", "Không có quyền truy cập")} />}
    </>
  )
}

function ReportFilters({ procurement, apply }: { procurement?: boolean; apply: (filters: Record<string, string>) => void }) {
  const { t } = useApp()
  return (
    <form className="report-filters panel" onSubmit={(event) => {
      event.preventDefault()
      const values = new FormData(event.currentTarget)
      apply(Object.fromEntries([...values].map(([name, value]) => [name, String(value)])))
    }} onReset={() => apply({})}>
      <label className="field">{t("Start date (UTC)", "Từ ngày (UTC)")}<input type="date" name="startDate" min="1970-01-01" max="9999-12-31" /></label>
      <label className="field">{t("End date (UTC)", "Đến ngày (UTC)")}<input type="date" name="endDate" min="1970-01-01" max="9999-12-31" /></label>
      {procurement && <OrderFields />}
      <div className="row">
        <Button type="submit">{t("Apply filters", "Áp dụng bộ lọc")}</Button>
        <Button type="reset" variant="outline">{t("Reset", "Đặt lại")}</Button>
      </div>
    </form>
  )
}

function Procurement() {
  const { t, locale } = useApp()
  const [filters, apply] = useState<Record<string, string>>({})
  const report = useResource<ProcurementReport>("reports/procurement", filters)
  const data = report.data?.data
  return (
    <section className="report-section" aria-labelledby="procurement-report">
      <h2 id="procurement-report">{t("Procurement activity", "Hoạt động mua hàng")}</h2>
      <ReportFilters procurement apply={apply} />
      <div className="row report-actions">
        <Link href={{ pathname: "/exports", query: { ...filters, startDate: data?.startDate, endDate: data?.endDate } }} className="link">{t("Export purchase orders", "Xuất đơn mua hàng")}</Link>
        <Button variant="outline" onClick={() => window.print()} disabled={!data}>
          {t("Print summary", "In tóm tắt")}
        </Button>
      </div>
      <Results query={report}>
        {data && <>
          <p className="report-print-label">{t("SIMULATION · Synthetic procurement data", "MÔ PHỎNG · Dữ liệu mua hàng tổng hợp")}</p>
          <Period start={data.startDate} end={data.endDate} />
          <Metrics rows={[
            [t("Orders created", "Đơn hàng đã tạo"), data.orders],
            [t("Open orders", "Đơn đang xử lý"), data.openOrders],
            [t("Committed value", "Giá trị cam kết"), formatVnd(data.committedVnd, locale)],
            [t("Posted receipts", "Phiếu nhập đã ghi sổ"), data.postedReceipts],
            [t("Received packs", "Số hộp đã nhận"), data.receivedPacks],
            [t("Accepted goods at PO prices", "Hàng đã nhận theo giá đơn mua"), formatVnd(data.acceptedMerchandiseNetVnd, locale)],
            [t("Accepted invoices", "Hóa đơn đã chấp nhận"), data.acceptedInvoices],
            [t("Accepted invoice value", "Giá trị hóa đơn đã chấp nhận"), formatVnd(data.invoicedVnd, locale)],
            [t("Invoice exceptions", "Hóa đơn có sai lệch"), data.exceptions],
          ]} />
        </>}
      </Results>
    </section>
  )
}

function AIQuality() {
  const { t } = useApp()
  const [filters, apply] = useState<Record<string, string>>({})
  const report = useResource<AIQualityReport>("reports/ai-quality", filters)
  const data = report.data?.data
  return (
    <section className="report-section" aria-labelledby="ai-quality-report">
      <h2 id="ai-quality-report">{t("Operational AI metrics", "Chỉ số AI vận hành")}</h2>
      <ReportFilters apply={apply} />
      <Results query={report}>
        {data && <>
          <Period start={data.startDate} end={data.endDate} />
          <Metrics rows={[
            [t("Documents", "Chứng từ"), data.documents],
            [t("Current match decisions", "Quyết định đối sánh hiện tại"), data.currentMatchDecisions],
            [t("Automatically matched", "Đối sánh tự động"), data.autoMatched],
            [t("Needs human review", "Cần người xem xét"), data.humanReview],
            [t("Provider calls", "Lượt gọi nhà cung cấp"), data.aiCalls],
            [t("Input tokens", "Token đầu vào"), data.inputTokens],
            [t("Output tokens", "Token đầu ra"), data.outputTokens],
            [t("Estimated cost (µUSD)", "Chi phí ước tính (µUSD)"), data.estimatedCostMicroUsd],
            [t("Provider p95 latency (ms)", "Độ trễ p95 nhà cung cấp (ms)"), data.p95ProviderLatencyMs ?? "—"],
          ]} />
        </>}
      </Results>
    </section>
  )
}

function Period({ start, end }: { start: string; end: string }) {
  const { t } = useApp()
  return <p className="muted small">{t("Reporting period", "Kỳ báo cáo")} <time dateTime={start}>{start}</time> – <time dateTime={end}>{end}</time> (UTC)</p>
}

function AuditLog() {
  const { t } = useApp()
  const [filters, apply] = useState({ q: "", action: "" })
  return (
    <>
      <PageHeader title={t("Audit log", "Nhật ký kiểm toán")} />
      <form className="report-filters panel" onSubmit={event => {
        event.preventDefault()
        const values = new FormData(event.currentTarget)
        apply({ q: String(values.get("q")).trim(), action: String(values.get("action")).trim() })
      }} onReset={() => apply({ q: "", action: "" })}>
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
          <Button type="reset" variant="outline">{t("Clear filters", "Xóa bộ lọc")}</Button>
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
      <Button variant="outline" disabled={log.isFetching} onClick={() => void log.refetch()}>
        {t("Refresh", "Làm mới")}
      </Button>
      <Results query={log}>
        <Grid name={t("Audit events", "Sự kiện kiểm toán")} rows={log.rows} identify={(item) => item.id} columns={[
          [t("Time", "Thời gian"), (item) => <time dateTime={item.createdAt}>{date(item.createdAt)}</time>],
          [t("Action", "Hành động"), (item) => item.action],
          [t("Record", "Bản ghi"), (item) => <>{item.entity} <code>{item.entityId}</code></>],
          [t("Actor", "Người thực hiện"), (item) => <code>{item.actorId}</code>],
          [t("Reason", "Lý do"), (item) => item.reason || "—"],
          [t("Request", "Yêu cầu"), (item) => (
            <details>
              <summary><code>{item.requestId}</code></summary>
              <p>{t("Version", "Phiên bản")} {item.version}</p>
              <p>Trace <code>{item.traceId}</code></p>
            </details>
          )],
        ]} />
        {log.pager}
      </Results>
    </>
  )
}
