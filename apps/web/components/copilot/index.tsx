"use client"

import { useEffect, useRef, useState } from "react"
import Link from "next/link"
import "./copilot.css"
import { WeeklyForm } from "./weekly"
import { DecisionPacketCard, isStaleProposalState } from "./decision-packet"
import { buildTurnStreamUrl, subscribeTurn } from "./stream"
import { Button, Empty, PageHeader, Status } from "@/components/ui"
import { Confirm } from "@/components/catalog/shared"
import { Results, useList, useResource, useSave } from "@/components/catalog/api"
import type { CopilotProposal, CopilotThread, CopilotThreadDetail, CopilotTurn, CopilotTurnEvent } from "@/lib/core.generated"
import { formatVnd } from "@/lib/design/money"
import { useApp } from "@/lib/app"

const toolNames: Record<string, readonly [string, string]> = {
  search_catalog: ["Search catalog", "Tìm danh mục"],
  get_sku: ["Read SKU", "Xem SKU"],
  get_inventory: ["Check stock", "Kiểm tra tồn kho"],
  compare_offers: ["Compare offers", "So sánh báo giá"],
  get_document_status: ["Read document status", "Xem trạng thái tài liệu"],
  list_review_tasks: ["List review tasks", "Xem tác vụ duyệt"],
  get_purchase_status: ["Read order status", "Xem trạng thái đơn mua"],
  get_invoice_exceptions: ["Read invoice discrepancies", "Xem chênh lệch hóa đơn"],
  preview_purchase_draft: ["Calculate draft totals", "Tính tổng bản nháp"],
  propose_purchase_draft: ["Prepare draft proposal", "Chuẩn bị đề xuất bản nháp"],
  get_weekly_procurement_snapshot: ["Read weekly snapshot", "Đọc snapshot tuần"],
  optimize_weekly_procurement: ["Analyze weekly plan", "Phân tích phương án tuần"],
}

export default function Copilot() {
  const { path, t, go, session } = useApp()
  const threadId = path.split("/")[2] || ""
  const threads = useList<CopilotThread>("copilot/threads")
  const { save, pending, feedback } = useSave()
  const [title, setTitle] = useState("")
  const query = useResource<CopilotThreadDetail>(
    "copilot/threads/" + threadId,
    {},
    !!threadId,
    (current) => current.state.data?.data.turns.some((turn) => turn.state === "RUNNING") ? 2000 : false,
  )
  const thread = query.data?.data.thread
  const turns = query.data?.data.turns ?? []

  return (
    <>
      <PageHeader
        title={t("Procurement Copilot", "Trợ lý mua hàng")}
        subtitle={t("Look up procurement records and review draft proposals.", "Tra cứu hồ sơ mua hàng và xem đề xuất bản nháp.")}
      />
      <div className="panel stack">
        <form
          className="stack"
          onSubmit={async (event) => {
            event.preventDefault()
            const created = await save<CopilotThread>({ path: "copilot/threads", body: { title: title.trim() } })
            if (created) {
              setTitle("")
              go("/copilot/" + created.id)
            }
          }}
        >
          <label className="field">
            {t("New conversation", "Hội thoại mới")}
            <input value={title} onChange={(event) => setTitle(event.target.value)} required maxLength={100} disabled={pending} />
          </label>
          <div><Button type="submit" disabled={pending || !title.trim()}>{t("Create conversation", "Tạo hội thoại")}</Button></div>
          {feedback}
        </form>
        <details key={threadId} open={!threadId} className="copilot-history">
          <summary>{t("Conversation history", "Lịch sử hội thoại")}</summary>
          <Results query={threads}>
            <nav aria-label={t("Conversations", "Hội thoại")}>
              <ul>
                {threads.rows.map((item) => (
                  <li key={item.id}>
                    <Link className="link copilot-link" href={"/copilot/" + item.id} aria-current={threadId === item.id ? "page" : undefined}>{item.title}</Link>
                  </li>
                ))}
              </ul>
            </nav>
            {threads.pager}
          </Results>
        </details>
      </div>
      {threadId ? (
        <Results query={query}>
          {thread && (
            <section className="panel stack" aria-label={thread.title}>
              <div className="between">
                <h2>{thread.title}</h2>
                <Button variant="outline" disabled={pending} onClick={async () => {
                  if (!window.confirm(t("Delete this conversation?", "Xóa hội thoại này?"))) return
                  if (await save({ path: "copilot/threads/" + thread.id, method: "DELETE", version: thread.version, body: {} })) go("/copilot")
                }}>
                  {t("Delete conversation", "Xóa hội thoại")}
                </Button>
              </div>
              {turns.map((turn) => (
                <TurnCard key={(session.tenant ?? "") + ":" + turn.id} turn={turn} tenant={session.tenant ?? ""} refresh={query.refetch} />
              ))}
              <WeeklyForm threadId={thread.id} busy={turns.some(turn => turn.state === "RUNNING")} />
              <MessageForm threadId={thread.id} busy={turns.filter((turn) => turn.state === "RUNNING").length >= 2} />
            </section>
          )}
        </Results>
      ) : <Empty title={t("Choose a conversation", "Chọn một hội thoại")} />}
    </>
  )
}

function MessageForm({ threadId, busy }: { threadId: string; busy: boolean }) {
  const { t, locale } = useApp()
  const { save, pending, feedback } = useSave()
  const [message, setMessage] = useState("")
  return (
    <form
      className="stack"
      onSubmit={async (event) => {
        event.preventDefault()
        if (await save({
          path: "copilot/threads/" + threadId + "/messages",
          body: { message: message.trim(), locale },
        })) setMessage("")
      }}
    >
      <label className="field">
        {t("Message", "Tin nhắn")}
        <textarea value={message} onChange={(event) => setMessage(event.target.value)} maxLength={4000} rows={3} required disabled={pending} />
      </label>
      {feedback}
      <div><Button type="submit" disabled={!message.trim() || pending || busy}>{t("Send", "Gửi")}</Button></div>
    </form>
  )
}

function TurnCard({ turn, tenant, refresh }: { turn: CopilotTurn; tenant: string; refresh: () => unknown }) {
  const { t } = useApp()
  const running = turn.state === "RUNNING"
  const lastEventIdRef = useRef("")
  const [resumeFromId, setResumeFromId] = useState("")
  const [paused, setPaused] = useState(false)
  useEffect(() => {
    if (!running || !tenant || paused) return
    const stream = new EventSource(buildTurnStreamUrl({ threadId: turn.threadId, turnId: turn.id, tenant, lastEventId: resumeFromId }))
    return subscribeTurn(stream, refresh, (eventId) => {
      lastEventIdRef.current = eventId
    })
  }, [running, tenant, paused, resumeFromId, turn.threadId, turn.id, refresh])

  return (
    <article className="panel stack">
      <p dir="auto">{turn.message}</p>
      <div className="row" role="status">
        <Status value={turn.state} />
        {running && (
          <>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => {
                if (!paused) {
                  setResumeFromId(lastEventIdRef.current)
                  setPaused(true)
                } else {
                  setPaused(false)
                }
              }}
            >
              {paused ? t("Resume stream", "Tiếp tục luồng") : t("Stop stream", "Dừng luồng")}
            </Button>
            <Confirm label={t("Cancel response", "Hủy câu trả lời")} target={t("Current turn", "Lượt hiện tại")}
              path={`copilot/threads/${turn.threadId}/turns/${turn.id}/cancel`} version={turn.version}
              description={t("Stop processing this message.", "Dừng xử lý tin nhắn này.")} />
          </>
        )}
      </div>
      {turn.events.map((event) => <TurnEvent key={event.id} event={event} />)}
    </article>
  )
}

function TurnEvent({ event }: { event: CopilotTurnEvent }) {
  const { t, date } = useApp()
  const tool = event.toolName && toolNames[event.toolName]
  return (
    <>
      {event.type === "tool.finished" && tool && (
        <p className="small">{t(...tool)} · <Status value={event.text ?? "COMPLETED"} /></p>
      )}
      {event.text && ["answer.delta", "turn.completed", "turn.error"].includes(event.type) && (
        <p dir="auto">{event.text === "CANCELLED" ? t("Response cancelled.", "Đã hủy câu trả lời.") : event.text}</p>
      )}
      {event.result && <ToolFacts tool={event.toolName} result={event.result} />}
      {event.decisionPacket && <DecisionPacketCard packet={event.decisionPacket} />}
      {event.sources?.length ? (
        <ul>
          {event.sources.filter((source) => /^\/(catalog|inventory|offers|documents|review|purchase-requests|purchase-orders|receiving|warehouses|invoices)(\/|\?|$)/.test(source.href)).map((source) => (
            <li key={source.href}><Link className="link copilot-link" href={source.href}>{source.label}</Link> · {date(source.asOf)}</li>
          ))}
        </ul>
      ) : null}
      {event.proposalId && <ProposalCard id={event.proposalId} />}
    </>
  )
}

function ToolFacts({ tool, result }: { tool?: string; result: Record<string, unknown> }) {
  const { t, locale } = useApp()
  const names: Record<string, [string, string]> = {
    skuCode: ["SKU", "SKU"], brand: ["Product", "Sản phẩm"], dosageForm: ["Form", "Dạng bào chế"],
    warehouseName: ["Warehouse", "Kho"], availableBaseUnits: ["Available units", "Đơn vị khả dụng"],
    physicalBaseUnits: ["On-hand units", "Đơn vị tồn kho"], baseUnit: ["Unit", "Đơn vị"],
    availablePacks: ["Available packs", "Số hộp khả dụng"], qtyPacks: ["Requested packs", "Số hộp yêu cầu"],
    priceVnd: ["Net price per pack", "Đơn giá chưa thuế"], netVnd: ["Net", "Tiền chưa thuế"],
    taxVnd: ["Tax", "Thuế"], totalVnd: ["Total", "Tổng cộng"], shippingVnd: ["Shipping", "Vận chuyển"],
    validTo: ["Valid through", "Hiệu lực đến"], leadDays: ["Lead time (days)", "Thời gian giao (ngày)"],
    status: ["Status", "Trạng thái"], declaredType: ["Document type", "Loại tài liệu"],
    version: ["Version", "Phiên bản"], poNo: ["Purchase order", "Đơn mua hàng"],
    receiptNo: ["Receipt", "Phiếu nhập"], totalReceivedPacks: ["Packs received", "Số hộp đã nhận"],
    invoiceNo: ["Invoice number", "Số hóa đơn"], blockingIssueCount: ["Open blockers", "Vấn đề đang chặn"],
    issueCode: ["Issue", "Vấn đề"], severity: ["Severity", "Mức độ"], reason: ["Reason", "Lý do"],
  }
  if (tool === "get_inventory" && result.known === false) {
    return <p>{t("No verified stock balance was found.", "Chưa có số dư tồn kho đã xác minh.")}</p>
  }
  if (tool === "compare_offers" && Array.isArray(result.offers) && result.offers.length === 0) {
    return <p>{t("No verified offer was found.", "Chưa có báo giá đã xác minh.")}</p>
  }
  const rawRows = result.candidates ?? result.items ?? result.offers ?? result.issues
  const rows: Record<string, unknown>[] = Array.isArray(rawRows) ?
    rawRows.filter((row): row is Record<string, unknown> => !!row && typeof row === "object" && !Array.isArray(row)) : []
  const values = (record: Record<string, unknown>) => Object.entries(names).flatMap(([key, labels]) => {
    const value = record[key]
    if (typeof value !== "string" && typeof value !== "number") return []
    if (value === "") return []
    return [<div key={key}><dt>{t(...labels)}</dt><dd>{
      key.endsWith("Vnd") ? formatVnd(String(value), locale) :
        key === "status" || key === "severity" ? <Status value={String(value)} /> : String(value)
    }</dd></div>]
  })
  const summary = values(result)
  return (
    <>
      {summary.length > 0 && <dl className="master-details">{summary}</dl>}
      {rows.map((row, index) => {
        const entries = values(row)
        return entries.length > 0 ? <dl key={index} className="master-details">{entries}</dl> : null
      })}
    </>
  )
}

function ProposalCard({ id }: { id: string }) {
  const { t, locale } = useApp()
  const path = "copilot/proposals/" + id
  const query = useResource<CopilotProposal>(path, {}, true, (current) =>
    current.state.data?.data.state === "PENDING_CONFIRMATION" ? 5000 : false,
  )
  const { save, pending, feedback } = useSave()
  const proposal = query.data?.data
  return (
    <Results query={query}>
      {proposal && (
        <section className="panel stack">
          <h3>{t("Draft purchase order", "Đơn mua nháp")}</h3>
          <dl className="master-details">
            <div><dt>{t("Supplier", "Nhà cung cấp")}</dt><dd>{proposal.preview.supplierName ?? proposal.preview.supplierId}</dd></div>
            <div><dt>{t("Warehouse", "Kho")}</dt><dd>{proposal.preview.warehouseName ?? proposal.preview.warehouseId}</dd></div>
            {proposal.preview.sourceRequestId && (
              <div>
                <dt>{t("Source purchase request", "Yêu cầu mua nguồn")}</dt>
                <dd className="break-all">{proposal.preview.sourceRequestId} · v{proposal.preview.sourceRequestVersion}</dd>
              </div>
            )}
            {proposal.preview.weekStartVn && (
              <div><dt>{t("Quote week", "Tuần báo giá")}</dt><dd>{proposal.preview.weekStartVn}</dd></div>
            )}
            {proposal.preview.budgetCapVnd && (
              <div><dt>{t("Budget cap", "Ngân sách tối đa")}</dt><dd>{formatVnd(proposal.preview.budgetCapVnd, locale)}</dd></div>
            )}
            {proposal.preview.inventoryRevision && (
              <div><dt>{t("Inventory revision", "Phiên bản tồn kho")}</dt><dd className="break-all">{proposal.preview.inventoryRevision.slice(0, 12)}</dd></div>
            )}
            <div><dt>{t("Discount", "Chiết khấu")}</dt><dd>{formatVnd(proposal.preview.discountVnd, locale)}</dd></div>
            <div><dt>{t("Tax", "Thuế")}</dt><dd>{formatVnd(proposal.preview.taxVnd, locale)}</dd></div>
            <div><dt>{t("Shipping", "Phí vận chuyển")}</dt><dd>{formatVnd(proposal.preview.shippingVnd, locale)}</dd></div>
          </dl>
          <p><Status value={proposal.state} /> · {t("Expires", "Hết hạn")} <time dateTime={proposal.expiresAt}>{
            new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(new Date(proposal.expiresAt))
          }</time></p>
          {isStaleProposalState(proposal.state) && (
            <p className="copilot-banner-warning" role="status">
              {t(
                "Proposal data expired or changed before confirmation. Run a new preview before confirming.",
                "Đề xuất đã hết hạn hoặc dữ liệu thay đổi trước khi xác nhận. Hãy chạy lại xem trước mới trước khi xác nhận.",
              )}
            </p>
          )}
          <ul>
            {proposal.preview.lines.map((line) => <li key={line.offerRevisionId}>
              {line.skuCode} × {line.qtyPacks} · {formatVnd(line.lineTotalVnd, locale)}
            </li>)}
          </ul>
          <strong>{t("Total", "Tổng cộng")} {formatVnd(proposal.preview.totalVnd, locale)}</strong>
          {feedback}
          {proposal.state === "PENDING_CONFIRMATION" && (
            <div className="actions">
              <Button disabled={pending} onClick={() => save({ path: path + "/confirm", body: { confirm: true }, version: proposal.version })}>
                {t("Confirm and create draft", "Xác nhận tạo bản nháp")}
              </Button>
              <Confirm label={t("Cancel proposal", "Hủy đề xuất")} target={t("Draft proposal", "Đề xuất bản nháp")}
                path={path + "/cancel"} version={proposal.version} description={t("Close this draft proposal.", "Đóng đề xuất bản nháp này.")} />
            </div>
          )}
          {proposal.purchaseOrderId && (
            <Link className="link copilot-link" href={"/purchase-orders/" + proposal.purchaseOrderId}>{t("Open draft order", "Mở đơn nháp")}</Link>
          )}
        </section>
      )}
    </Results>
  )
}
