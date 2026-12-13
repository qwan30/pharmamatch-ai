"use client"

import Link from "next/link"
import { useState } from "react"
import { Results, useDirectory, useList, useResource } from "@/components/catalog/api"
import { Grid } from "@/components/catalog/shared"
import { servicePage } from "@/components/nav"
import { Button, Empty, PageHeader } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { AIQualityReport, Audit, DashboardSummary, ProcurementReport, Supplier, Warehouse } from "@/lib/core.generated"
import { formatVnd } from "@/lib/design/money"
import { statuses } from "@/lib/labels"
import "../catalog/catalog.css"
import "./reporting.css"

const orderStatuses = [
  "DRAFT", "SUBMITTED", "APPROVED", "REJECTED", "DISPATCH_PENDING", "DISPATCHED",
  "PARTIALLY_RECEIVED", "RECEIVED", "CLOSED", "CANCELLED",
]

type Metric = [label: string, value: number | string, href?: string]

export default function Reporting() {
  const { path, w, t } = useApp()
  const [, section, page, extra] = path.split("/")
  if (!servicePage(section, w.permissions)) return <Empty title={t("Access restricted", "Không có quyền truy cập")} />
  if (section === "dashboard" && !page) return <Dashboard />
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
  const warehouses = useDirectory<Warehouse>("warehouses", {}, Boolean(procurement))
  const suppliers = useDirectory<Supplier>("suppliers", {}, Boolean(procurement))
  return (
    <form className="report-filters panel" onSubmit={(event) => {
      event.preventDefault()
      const values = new FormData(event.currentTarget)
      apply(Object.fromEntries([...values].map(([name, value]) => [name, String(value)])))
    }} onReset={() => apply({})}>
      <label className="field">{t("Start date (UTC)", "Từ ngày (UTC)")}<input type="date" name="from" min="1970-01-01" max="9999-12-31" /></label>
      <label className="field">{t("End date (UTC)", "Đến ngày (UTC)")}<input type="date" name="to" min="1970-01-01" max="9999-12-31" /></label>
      {procurement && (
        <>
          <label className="field">
            {t("Warehouse", "Kho")}
            <select name="warehouseId" disabled={warehouses.isLoading || Boolean(warehouses.error)}>
              <option value="">{t("All warehouses", "Tất cả kho")}</option>
              {warehouses.data?.map((value) => <option key={value.id} value={value.id}>{value.name}</option>)}
            </select>
          </label>
          <label className="field">
            {t("Supplier", "Nhà cung cấp")}
            <select name="supplierId" disabled={suppliers.isLoading || Boolean(suppliers.error)}>
              <option value="">{t("All suppliers", "Tất cả nhà cung cấp")}</option>
              {suppliers.data?.map((value) => <option key={value.id} value={value.id}>{value.name}</option>)}
            </select>
          </label>
          <label className="field">
            {t("Order status", "Trạng thái đơn hàng")}
            <select name="status">
              <option value="">{t("All statuses", "Tất cả trạng thái")}</option>
              {orderStatuses.map((value) => <option key={value} value={value}>{value === "DISPATCH_PENDING" ? t("Dispatch pending", "Chờ gửi") : t(statuses[value][0], statuses[value][1])}</option>)}
            </select>
          </label>
        </>
      )}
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
      <Results query={report}>
        {data && <>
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
  const { t, date } = useApp()
  const log = useList<Audit>("audit-events")
  return (
    <>
      <PageHeader title={t("Audit log", "Nhật ký kiểm toán")} />
      <Results query={log}>
        <Grid name={t("Audit events", "Sự kiện kiểm toán")} rows={log.rows} identify={(item) => item.id} columns={[
          [t("Time", "Thời gian"), (item) => <time dateTime={item.createdAt}>{date(item.createdAt)}</time>],
          [t("Action", "Hành động"), (item) => item.action],
          [t("Record", "Bản ghi"), (item) => <>{item.entity} <code>{item.entityId}</code></>],
          [t("Actor", "Người thực hiện"), (item) => <code>{item.actorId}</code>],
          [t("Reason", "Lý do"), (item) => item.reason || "—"],
          [t("Request", "Yêu cầu"), (item) => <code>{item.requestId}</code>],
        ]} />
        {log.pager}
      </Results>
    </>
  )
}
