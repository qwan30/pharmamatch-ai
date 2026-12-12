import { useState, type ReactNode } from "react"
import Link from "next/link"
import { Download, RotateCcw } from "lucide-react"
import { Button, Empty, PageHeader, Status, Tabs } from "@/components/ui"
import { useApp } from "@/lib/app"
import { allowed } from "@/lib/navigation"
import { statuses } from "@/lib/labels"
import { columns, initial, reportRows, type ReportView, views } from "./reports"
import { Allocation } from "./dashboard"

export function Dates({
  from,
  to,
  change,
}: {
  from: string
  to: string
  change: (from: string, to: string) => void
}) {
  const { t } = useApp()
  return (
    <>
      <label className="field">
        {t("From", "Từ ngày")}
        <input type="date" value={from} max={to || undefined} onChange={(e) => change(e.target.value, to)} />
      </label>
      <label className="field">
        {t("To", "Đến ngày")}
        <input type="date" value={to} min={from || undefined} onChange={(e) => change(from, e.target.value)} />
      </label>
    </>
  )
}
export function FilterSelect({
  value,
  onChange,
  label,
  options,
}: {
  value: string
  onChange: (v: string) => void
  label: string
  options: { id: string; name: string }[]
}) {
  const { t } = useApp()
  return (
    <label className="field">
      {label}
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">{t("All", "Tất cả")}</option>
        {options.map((o) => (
          <option value={o.id} key={o.id}>
            {o.name}
          </option>
        ))}
      </select>
    </label>
  )
}
export function PagedTable<T>({
  headers,
  rows,
  render,
  caption,
}: {
  headers: string[]
  rows: T[]
  render: (r: T) => ReactNode
  caption: string
}) {
  const { t } = useApp()
  const [selected, setSelected] = useState(0)
  const page = Math.max(0, Math.min(selected, Math.ceil(rows.length / 20) - 1))
  if (!rows.length)
    return (
      <Empty
        title={t("No matching records", "Không tìm thấy dữ liệu")}
        description={t("Try other filters.", "Thử điều kiện lọc khác.")}
      />
    )
  return (
    <div className="stack">
      <div className="table-wrap" role="region" aria-label={caption} tabIndex={0}>
        <table aria-label={caption}>
          <thead>
            <tr>
              {headers.map((h) => (
                <th scope="col" key={h}>
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>{rows.slice(page * 20, page * 20 + 20).map(render)}</tbody>
        </table>
      </div>
      <div className="between">
        <span className="muted small">
          {page * 20 + 1}–{Math.min(page * 20 + 20, rows.length)} / {rows.length}
        </span>
        {rows.length > 20 && (
          <div className="row">
            <Button variant="outline" size="sm" disabled={!page} onClick={() => setSelected(page - 1)}>
              {t("Previous", "Trước")}
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page * 20 + 20 >= rows.length}
              onClick={() => setSelected(page + 1)}
            >
              {t("Next", "Tiếp")}
            </Button>
          </div>
        )}
      </div>
    </div>
  )
}
const tone = (status: string) =>
  ({
    success: "olive",
    danger: "peach",
    warning: "yellow",
    info: "lavender",
    priority: "peach",
    neutral: "cream",
    ai: "lavender",
  })[statuses[status]?.[2] ?? "neutral"]

export function Reports() {
  const { t, w, actor, act, pending, locale, money, date, notify } = useApp()
  const [f, setFilters] = useState(initial)
  const [historyView, setHistory] = useState(false)
  const history = w.audit.filter((a) => a.action === "insights.export")
  const historyTitle = t("Export history", "Lịch sử xuất báo cáo")
  const viewsByName = {
    orders: t("Procurement", "Mua hàng"),
    inventory: t("Inventory", "Tồn kho"),
    matching: t("Matching", "Đối sánh"),
    usage: t("AI usage", "Sử dụng AI"),
  }
  const update = (delta: Partial<typeof f>) => setFilters({ ...f, ...delta })
  const tabs = (
    <Tabs
      items={[
        ...views.map((value) => ({ value, label: viewsByName[value] })),
        { value: "exports", label: historyTitle, count: history.length },
      ]}
      value={historyView ? "exports" : f.view}
      onChange={(view) => {
        setHistory(view === "exports")
        if (view !== "exports" && view !== f.view) setFilters({ ...initial, view: view as ReportView })
      }}
    />
  )
  if (historyView)
    return (
      <>
        <PageHeader title={t("Reports", "Báo cáo")} subtitle={w.name + " · UTC+7"} />
        {tabs}
        <p className="notice">
          {t(
            "Files are generated on demand. Open the relevant report to export the latest data.",
            "Tệp được tạo theo yêu cầu. Mở báo cáo tương ứng để xuất dữ liệu mới nhất.",
          )}
        </p>
        <PagedTable
          caption={historyTitle}
          headers={[
            t("Event", "Sự kiện"),
            t("Generated", "Thời điểm tạo"),
            t("Actor", "Người thực hiện"),
            t("Report", "Báo cáo"),
            t("Format", "Định dạng"),
          ]}
          rows={history}
          render={(a) => (
            <tr key={a.id}>
              <td>{a.id}</td>
              <td>{date(a.time)}</td>
              <td>{w.members.find((m) => m.id === a.actor)?.name ?? a.actor}</td>
              <td>{viewsByName[a.target as ReportView] ?? a.target}</td>
              <td>CSV</td>
            </tr>
          )}
        />
      </>
    )
  const all = reportRows(w, { ...initial, view: f.view })
  const options = Array.from(new Set(all.map((r) => r.status))).map((id) => ({
    id,
    name: statuses[id] ? t(statuses[id][0], statuses[id][1]) : id,
  }))
  const rows = reportRows(w, f)
  const invalid = !!f.to && f.from > f.to
  const exportData = async () => {
    const result = await act("insights.export", { ...f, locale })
    if (!result?.csv) return
    const url = URL.createObjectURL(new Blob([result.csv], { type: "text/csv;charset=utf-8" }))
    const a = document.createElement("a")
    a.href = url
    a.download = "SIMULATION-" + f.view + "-" + w.id + ".csv"
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 30000)
    notify(t("CSV prepared for download.", "Đã tạo tệp CSV để tải xuống."))
  }
  const distribution = options
    .map(({ id, name }) => ({
      key: id,
      label: name,
      tone: tone(id),
      count: rows.filter((r) => r.status === id).length,
    }))
    .filter((r) => r.count)
  const total = (i: number) => rows.reduce((sum, row) => sum + Number(row.cells[i]), 0)
  const summary = {
    orders: () => [
      money(total(5)),
      t(
        "Selected order value, including drafts and cancellations unless filtered.",
        "Tổng sau thuế của các đơn đã chọn, gồm cả đơn nháp và đã hủy nếu chưa lọc.",
      ),
    ],
    inventory: () => [
      String(total(3)),
      t(
        "Base units on hand, including quarantined lots. Dates filter lot expiry.",
        "Đơn vị cơ sở đang lưu kho, kể cả lô cách ly. Lọc ngày theo hạn dùng.",
      ),
    ],
    matching: () => [
      total(3) + " / " + total(2),
      t(
        "Automatic matches across all selected rows. This measures coverage.",
        "Số dòng ghép tự động trên tổng số dòng đã chọn. Đây là độ phủ.",
      ),
    ],
    usage: () => [
      String(rows.length),
      t(
        "Local assistant and evaluation actions. No external provider is connected. Token, latency and billing data are unavailable.",
        "Thao tác trợ lý và đánh giá cục bộ. Chưa kết nối nhà cung cấp bên ngoài nên không có dữ liệu token, độ trễ và hóa đơn.",
      ),
    ],
  }[f.view]()
  return (
    <>
      <PageHeader
        title={t("Reports", "Báo cáo")}
        subtitle={
          w.name +
          " · " +
          (f.view === "inventory" ? t("By expiry date", "Theo hạn dùng") : t("By creation date", "Theo ngày tạo")) +
          " · UTC+7"
        }
      >
        <Button onClick={exportData} disabled={pending || !rows.length || invalid}>
          <Download />
          {t("Export CSV", "Xuất CSV")}
        </Button>
      </PageHeader>
      {tabs}
      <section className="panel stack">
        <div className="toolbar ins-filters">
          <Dates from={f.from} to={f.to} change={(from, to) => update({ from, to })} />
          {(f.view === "orders" || f.view === "inventory") && (
            <FilterSelect
              label={t("Warehouse", "Kho")}
              value={f.warehouse}
              options={w.warehouses}
              onChange={(warehouse) => update({ warehouse })}
            />
          )}
          {(f.view === "orders" || f.view === "matching") && (
            <FilterSelect
              label={t("Supplier", "Nhà cung cấp")}
              value={f.supplier}
              options={w.suppliers}
              onChange={(supplier) => update({ supplier })}
            />
          )}
          <FilterSelect
            label={f.view === "usage" ? t("Action", "Thao tác") : t("Status", "Trạng thái")}
            value={f.status}
            options={options}
            onChange={(status) => update({ status })}
          />
          <Button variant="outline" onClick={() => setFilters({ ...initial, view: f.view })}>
            <RotateCcw />
            {t("Reset", "Đặt lại")}
          </Button>
        </div>
        {invalid && (
          <p role="alert" className="notice danger">
            {t("End date must follow start date.", "Ngày kết thúc phải từ ngày bắt đầu trở đi.")}
          </p>
        )}
      </section>
      <div className="ins-pair">
        <div className="panel stack">
          <span className="muted">{viewsByName[f.view]}</span>
          <strong className="ins-total numeric">{rows.length ? summary[0] : "—"}</strong>
          <p className="muted">{summary[1]}</p>
        </div>
        <div className="panel stack">
          <h3>{f.view === "usage" ? t("Actions", "Thao tác") : t("Status breakdown", "Phân bố trạng thái")}</h3>
          {distribution.length ? (
            <Allocation rows={distribution} />
          ) : (
            <p className="muted">{t("No data", "Chưa có dữ liệu")}</p>
          )}
        </div>
      </div>
      <PagedTable
        key={JSON.stringify(f)}
        rows={rows}
        caption={viewsByName[f.view]}
        headers={columns(f.view, t)}
        render={(r) => (
          <tr key={r.id}>
            <td>
              {r.href && allowed(actor, r.href) ? (
                <Link className="link" href={r.href}>
                  {r.id}
                </Link>
              ) : (
                r.id
              )}
            </td>
            <td>{date(r.day)}</td>
            <td>
              <Status value={r.status} />
            </td>
            {r.cells.map((v, i) => (
              <td key={i} className={typeof v === "number" ? "numeric" : undefined}>
                {typeof v === "number" && f.view === "orders" ? money(v) : v === "" ? "—" : v}
              </td>
            ))}
          </tr>
        )}
      />
    </>
  )
}
