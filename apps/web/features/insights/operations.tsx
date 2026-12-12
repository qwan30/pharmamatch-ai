import { useState } from "react"
import Link from "next/link"
import { ArrowUpRight, FileClock, RotateCcw, XCircle } from "lucide-react"
import { Badge, Button, Modal, PageHeader, Search, Status, Tabs } from "@/components/ui"
import { useApp } from "@/lib/app"
import { allowed } from "@/lib/navigation"
import { within } from "./reports"
import { Dates, FilterSelect, PagedTable } from "./reports-panel"
import { Metrics } from "./dashboard"

function timestamp(iso: string, locale: string) {
  return new Intl.DateTimeFormat(locale === "vi" ? "vi-VN" : "en-GB", {
    dateStyle: "short",
    timeStyle: "medium",
    timeZone: "Asia/Ho_Chi_Minh",
  }).format(new Date(iso))
}
const matches = (q: string, ...values: string[]) =>
  values.join(" ").toLocaleLowerCase().includes(q.trim().toLocaleLowerCase())
const actionLabels: Record<string, [string, string]> = {
  "insights.ask": ["Ask copilot", "Hỏi trợ lý"],
  "insights.confirm": ["Create draft", "Tạo đơn nháp"],
  "insights.cancel": ["Cancel proposal", "Hủy đề xuất"],
  "insights.export": ["Export report", "Xuất báo cáo"],
  "insights.evaluate": ["Run evaluation", "Chạy đánh giá"],
  "purchasing.order.submit": ["Submit order", "Trình đơn"],
  "approval.approved": ["Approve order", "Phê duyệt đơn"],
  "approval.rejected": ["Reject order", "Từ chối đơn"],
  "approval.dispatched": ["Dispatch order", "Gửi đơn"],
  "approval.received": ["Receive order", "Nhận đơn"],
  "records.retry": ["Retry document", "Thử lại tài liệu"],
  "records.cancel": ["Cancel job", "Hủy tác vụ"],
}
function routeFor(target: string) {
  const route: Record<string, string> = {
    PO: "purchase-orders",
    DOC: "documents",
    INV: "invoices",
    RCV: "receipts",
    PR: "purchase-requests",
    SYN: "catalog",
    SUP: "suppliers",
    EVAL: "operations/evaluations",
  }
  const routeName = route[target.split("-")[0]]
  if (!routeName || !/^([A-Z]+-)+[A-Z0-9-]+$/.test(target)) return
  return "/" + routeName + (routeName === "operations/evaluations" ? "" : "/" + target)
}
export function Audit() {
  const { w, t, actor, locale } = useApp()
  const [q, search] = useState("")
  const [member, filterMember] = useState("")
  const [action, filterAction] = useState("")
  const [selected, select] = useState("")
  const [[from, to], setDates] = useState(["", ""])
  const who = (id: string) => w.members.find((u) => u.id === id)?.name ?? id
  const label = (id: string) => (actionLabels[id] ? t(...actionLabels[id]) : id)
  const rows = w.audit
    .filter(
      (a) =>
        (!member || member === a.actor) &&
        (!action || action === a.action) &&
        within(a.time, from, to) &&
        matches(q, a.id, a.reason, a.action, label(a.action), who(a.actor), a.target),
    )
    .sort((a, b) => b.time.localeCompare(a.time))
  const active = w.audit.find((a) => a.id === selected)
  const destination = active ? routeFor(active.target) : undefined
  const options = (prop: "actor" | "action", name: (id: string) => string) =>
    [...new Set(w.audit.map((a) => a[prop]))].map((id) => ({ id, name: name(id) }))
  const headers = [
    t("Event", "Sự kiện"),
    t("Time", "Thời điểm"),
    t("Actor", "Người thực hiện"),
    t("Action", "Thao tác"),
    t("Target", "Đối tượng"),
    t("Reason", "Lý do"),
  ]
  return (
    <>
      <PageHeader title={t("Audit log", "Nhật ký kiểm toán")} subtitle={w.name + " · UTC+7"} />
      <div className="panel stack">
        <Search
          value={q}
          onChange={search}
          placeholder={t(
            "Search event, actor, record or reason",
            "Tìm sự kiện, người thực hiện, đối tượng hoặc lý do",
          )}
        />
        <div className="toolbar ins-filters">
          <Dates from={from} to={to} change={(a, b) => setDates([a, b])} />
          <FilterSelect label={headers[2]} options={options("actor", who)} value={member} onChange={filterMember} />
          <FilterSelect
            label={headers[3]}
            options={options("action", label)}
            value={action}
            onChange={filterAction}
          />
          <Button
            variant="outline"
            onClick={() => {
              search("")
              setDates(["", ""])
              filterMember("")
              filterAction("")
            }}
          >
            <RotateCcw />
            {t("Reset", "Đặt lại")}
          </Button>
        </div>
      </div>
      <PagedTable
        key={JSON.stringify({ q, member, action, from, to })}
        headers={headers}
        caption={t("Audit events", "Các sự kiện kiểm toán")}
        rows={rows}
        render={(a) => (
          <tr key={a.id}>
            <td>
              <Button variant="ghost" size="sm" onClick={() => select(a.id)}>
                <FileClock />
                {a.id}
              </Button>
            </td>
            <td>{timestamp(a.time, locale)}</td>
            <td>{who(a.actor)}</td>
            <td>{label(a.action)}</td>
            <td>{a.target || "—"}</td>
            <td className="ins-truncate">{a.reason || "—"}</td>
          </tr>
        )}
      />
      {active && (
        <Modal
          open
          onClose={() => select("")}
          title={active.id}
          description={t("Recorded event details", "Chi tiết sự kiện")}
        >
          <div className="stack">
            <dl className="ins-attrs">
              {[
                active.id,
                timestamp(active.time, locale),
                who(active.actor),
                active.action,
                active.target,
                active.reason,
              ].map((v, i) => (
                <div key={headers[i]}>
                  <dt>{headers[i]}</dt>
                  <dd>{v || "—"}</dd>
                </div>
              ))}
            </dl>
            {destination && allowed(actor, destination) && (
              <Link className="link row" href={destination}>
                {t("View record", "Xem bản ghi")}
                <ArrowUpRight size={15} />
              </Link>
            )}
            <Button
              variant="outline"
              onClick={() => {
                search(active.target)
                filterAction("")
                filterMember("")
                setDates(["", ""])
                select("")
              }}
            >
              {t("Trace this record", "Theo dõi bản ghi này")}
            </Button>
          </div>
        </Modal>
      )}
    </>
  )
}
export function Jobs() {
  const { w, t, actor, pending, act, locale } = useApp()
  const [q, search] = useState("")
  const [status, setStatus] = useState("all")
  const [selected, select] = useState("")
  const [cancel, setCancel] = useState(false)
  const docs = w.documents
  const active = docs.find((d) => d.id === selected)
  const type = (state: string) =>
    state === "FAILED"
      ? "FAILED"
      : state === "QUEUED"
        ? "QUEUED"
        : ["REJECTED", "CANCELLED"].includes(state)
          ? "CANCELLED"
          : "SUCCEEDED"
  const stages = [
    { value: "QUEUED", label: t("Queued", "Đang chờ") },
    { value: "SUCCEEDED", label: t("Completed", "Hoàn thành") },
    { value: "FAILED", label: t("Failed", "Thất bại") },
    { value: "CANCELLED", label: t("Stopped", "Đã dừng") },
  ].map((item) => ({ ...item, count: docs.filter((d) => type(d.status) === item.value).length }))
  const filtered = docs.filter(
    (d) =>
      (status === "all" || type(d.status) === status) && matches(q, d.id, d.issue ?? "", d.status, d.run.toString()),
  )
  const events = w.audit.filter((a) => a.target === selected).sort((a, b) => a.time.localeCompare(b.time))
  const actOn = async (action: "retry" | "cancel") => {
    const result = await act("records." + action, { id: selected })
    if (result) {
      setCancel(false)
      select("")
    }
  }
  const headers = [
    t("Document job", "Tác vụ tài liệu"),
    t("Run", "Lần chạy"),
    t("Created", "Thời điểm tạo"),
    t("Processing", "Xử lý"),
    t("Document", "Tài liệu"),
    t("Error", "Lỗi"),
  ]
  return (
    <>
      <PageHeader
        title={t("Processing jobs", "Tác vụ xử lý")}
        subtitle={t(
          "Latest local run for each document · UTC+7",
          "Lần chạy cục bộ gần nhất của từng tài liệu · UTC+7",
        )}
      />
      <Metrics items={stages.map((s) => ({ label: s.label, value: s.count }))} />
      <div className="between">
        <Tabs
          items={[{ value: "all", label: t("All", "Tất cả"), count: docs.length }, ...stages]}
          value={status}
          onChange={setStatus}
        />
        <Search value={q} onChange={search} placeholder={t("Search ID or error", "Tìm mã hoặc lỗi")} />
      </div>
      <PagedTable
        key={q + status}
        rows={filtered}
        headers={headers}
        caption={t("Latest document runs", "Lần chạy tài liệu gần nhất")}
        render={(d) => (
          <tr key={d.id}>
            <td>
              <Button variant="outline" size="sm" onClick={() => select(d.id)}>
                {d.id}
                <ArrowUpRight />
              </Button>
            </td>
            <td>{d.run}</td>
            <td>{timestamp(d.created, locale)}</td>
            <td>
              <Status value={type(d.status)} />
            </td>
            <td>
              <Status value={d.status} />
            </td>
            <td>{d.issue || "—"}</td>
          </tr>
        )}
      />
      <p className="notice">
        {t(
          "Local processing has no worker leases, external provider charges or distributed traces.",
          "Xử lý cục bộ không sử dụng phiên giữ tác vụ, phí nhà cung cấp bên ngoài hay truy vết phân tán.",
        )}
      </p>
      {active && (
        <Modal
          open
          onClose={() => {
            setCancel(false)
            select("")
          }}
          title={active.id + " · " + t("Run", "Lần chạy") + " " + active.run}
          description={timestamp(active.created, locale) + " · UTC+7"}
          footer={
            ["FAILED", "QUEUED"].includes(active.status) ? (
              cancel ? (
                <>
                  <Button variant="outline" disabled={pending} onClick={() => setCancel(false)}>
                    {t("Back", "Quay lại")}
                  </Button>
                  <Button variant="destructive" disabled={pending} onClick={() => actOn("cancel")}>
                    {t("Confirm cancellation", "Xác nhận hủy")}
                  </Button>
                </>
              ) : (
                <>
                  <Button variant="outline" disabled={pending} onClick={() => setCancel(true)}>
                    <XCircle />
                    {t("Cancel job", "Hủy tác vụ")}
                  </Button>
                  <Button disabled={pending} onClick={() => actOn("retry")}>
                    <RotateCcw />
                    {t("Retry", "Thử lại")}
                  </Button>
                </>
              )
            ) : null
          }
        >
          <div className="stack">
            <div className="between">
              <Status value={active.status} />
              <Badge>v{active.version}</Badge>
            </div>
            {active.issue && (
              <div className="notice danger">
                {active.issue}
                {active.issue === "INTERRUPTED"
                  ? " · " +
                    t("Processing was interrupted. Retry this run.", "Quá trình xử lý bị gián đoạn. Hãy thử lại.")
                  : ""}
              </div>
            )}
            {cancel && (
              <p className="notice warning">{t("Cancel processing of this document?", "Hủy xử lý tài liệu này?")}</p>
            )}
            {allowed(actor, "/documents") && (
              <Link className="row link" href={"/documents/" + active.id}>
                {active.name}
                <ArrowUpRight size={16} />
              </Link>
            )}
            <h3>{t("Recorded activity", "Hoạt động đã ghi nhận")}</h3>
            <div className="between">
              <span>{t("Document created", "Tạo tài liệu")}</span>
              <span>{timestamp(active.created, locale)}</span>
            </div>
            {events.map((e) => (
              <div className="between" key={e.id}>
                <span>{e.action}</span>
                <span>{timestamp(e.time, locale)}</span>
              </div>
            ))}
          </div>
        </Modal>
      )}
    </>
  )
}
