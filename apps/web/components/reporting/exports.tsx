"use client"

import { useState } from "react"
import { useSearchParams } from "next/navigation"
import { Feedback, Results, send, useList, useSave } from "@/components/catalog/api"
import { Grid } from "@/components/catalog/shared"
import { Button, PageHeader, Status } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { ReportExport, ReportExportInput } from "@/lib/core.generated"
import { OrderFields, orderStatus } from "./fields"

export function Exports() {
  const { t, date } = useApp()
  const initial = Object.fromEntries(useSearchParams())
  const [format, setFormat] = useState<ReportExportInput["format"]>("CSV")
  const { save, pending, feedback } = useSave()
  const exports = useList<ReportExport>("reports/exports", {}, 4_000)
  return (
    <>
      <PageHeader
        title={t("Exports", "Tệp xuất")}
        subtitle={t("Download synthetic purchase orders. Files expire after 24 hours.", "Tải đơn mua hàng mô phỏng. Tệp hết hạn sau 24 giờ.")}
      />
      <form className="report-filters panel" onSubmit={(event) => {
        event.preventDefault()
        const submitted = new FormData(event.currentTarget)
        const startDate = String(submitted.get("startDate") ?? "")
        const endDate = String(submitted.get("endDate") ?? "")
        const body: ReportExportInput = { format }
        if (startDate) body.startDate = startDate
        if (endDate) body.endDate = endDate
        const warehouse = String(submitted.get("warehouseId") ?? "")
        const supplier = String(submitted.get("supplierId") ?? "")
        const status = orderStatus(String(submitted.get("status") ?? ""))
        if (warehouse) body.warehouseId = warehouse
        if (supplier) body.supplierId = supplier
        if (status) body.status = status
        void save<ReportExport>({ path: "reports/exports", body }).then((created) => {
          if (created) void exports.refetch()
        })
      }}>
        <label className="field">
          {t("Format", "Định dạng")}
          <select value={format} onChange={(event) => setFormat(event.target.value === "XLSX" ? "XLSX" : "CSV")}>
            <option value="CSV">CSV</option>
            <option value="XLSX">XLSX</option>
          </select>
        </label>
        <label className="field">{t("Start date (UTC)", "Từ ngày (UTC)")}<input name="startDate" type="date" min="1970-01-01" max="9999-12-31" defaultValue={initial.startDate} /></label>
        <label className="field">{t("End date (UTC)", "Đến ngày (UTC)")}<input name="endDate" type="date" min="1970-01-01" max="9999-12-31" defaultValue={initial.endDate} /></label>
        <OrderFields initial={initial} />
        <div className="actions"><Button type="submit" disabled={pending}>{t("Create export", "Tạo tệp xuất")}</Button></div>
        {feedback}
      </form>
      <Results query={exports}>
        <Grid name={t("Purchase order exports", "Tệp xuất đơn mua")} rows={exports.rows} identify={(item) => item.id} columns={[
          [t("Format", "Định dạng"), (item) => item.filters.format],
          [t("Reporting period (UTC)", "Kỳ báo cáo (UTC)"), (item) => <>{item.filters.startDate} – {item.filters.endDate}</>],
          [t("Created", "Đã tạo"), (item) => date(item.createdAt)],
          [t("Expires", "Hết hạn"), (item) => date(item.expiresAt)],
          [t("Status", "Trạng thái"), (item) => <Status value={item.state} />],
          [t("Download", "Tải xuống"), (item) => item.state === "SUCCEEDED" ? <Download id={item.id} /> : "—"],
        ]} />
        {exports.pager}
      </Results>
    </>
  )
}

function Download({ id }: { id: string }) {
  const { t, session: { tenant } } = useApp()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<unknown>()
  const [token, setToken] = useState("")
  return (
    <div className="stack">
      { token ? (
        <a className="link" href={"/api/storage/download/" + encodeURIComponent(token) + "?kind=report"}
          download onClick={() => setToken("")}>
          {t("Download file", "Tải tệp")}
        </a>
      ) : (
        <Button size="sm" variant="outline" disabled={pending} onClick={async () => {
          setPending(true)
          setError(undefined)
          try {
            const response = await send<ReportExport>("reports/exports/" + id + "/download-url", tenant, {})
            if (response.data.downloadToken) setToken(response.data.downloadToken)
          } catch (cause) {
            setError(cause)
          } finally {
            setPending(false)
          }
        }}>{t("Get download link", "Lấy liên kết tải")}</Button>
      )}
      {error ? <Feedback error={error} /> : null}
    </div>
  )
}
