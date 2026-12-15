"use client"
import { useState, type ReactNode } from "react"
import Link from "next/link"
import { ChartNoAxesCombined, ChartPie, Check, CheckCircle2, ShieldAlert, Wallet, XCircle } from "lucide-react"
import type { ApprovalQueueItem, PurchaseOrder } from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { formatVnd } from "@/lib/design/money"
import { roles } from "@/lib/labels"
import { Badge, Button, Empty, Modal, PageHeader, Status, Tabs } from "@/components/ui"
import { Results, useList, useSave } from "@/components/catalog/api"
import { reason } from "@/components/catalog/reasons"
import { ProgressGauge, ProportionalBar, StatusDonut, type ChartTone } from "@/components/charts"
import "../charts/charts.css"

const WAREHOUSE_TONES: ChartTone[] = ["olive", "lavender", "yellow", "peach", "mauve"]

export function ApprovalsInbox() {
  const { t } = useApp()
  const [status, setStatus] = useState("")

  return (
    <>
      <PageHeader
        title={t("Approvals", "Phê duyệt")}
        subtitle={t(
          "Review immutable purchase order snapshots awaiting your independent authorization.",
          "Kiểm tra bản chụp đơn mua hàng bất biến đang chờ phê duyệt độc lập.",
        )}
      />

      <Tabs
        value={status}
        onChange={setStatus}
        items={[
          { value: "", label: t("Pending", "Chờ duyệt") },
          { value: "APPROVED", label: t("Approved", "Đã duyệt") },
          { value: "REJECTED", label: t("Rejected", "Từ chối") },
          { value: "INVALIDATED", label: t("Invalidated", "Hủy hiệu lực") },
        ]}
      />

      <ApprovalQueue key={status} status={status} />
    </>
  )
}

function ApprovalQueue({ status }: { status: string }) {
  const { t, locale, date, notify } = useApp()
  const [selected, setSelected] = useState<{ item: ApprovalQueueItem; mode: "approve" | "reject" } | null>(null)
  const { save, pending, feedback } = useSave()
  const query = useList<ApprovalQueueItem>("approvals", { status })

  const roleLabel = (role: string) => t(role, roles[role as keyof typeof roles] ?? role)
  const rows = query.rows
  const pendingByPo = new Map<string, ApprovalQueueItem>()
  for (const item of rows) {
    if (item.status !== "PENDING") continue
    const prev = pendingByPo.get(item.purchaseOrderId)
    if (!prev || item.stepNo < prev.stepNo) pendingByPo.set(item.purchaseOrderId, item)
  }
  const activePending = [...pendingByPo.values()]
  const activePendingIds = new Set(activePending.map((i) => i.stepId))
  const visibleRows = rows.filter((i) => i.status !== "PENDING" || activePendingIds.has(i.stepId))
  const pendingItems = activePending
  const approvedItems = visibleRows.filter((i) => i.status === "APPROVED")
  const rejectedItems = visibleRows.filter((i) => i.status === "REJECTED")
  const invalidatedItems = visibleRows.filter((i) => i.status === "INVALIDATED")
  const pendingBig = pendingItems.reduce((sum, i) => sum + BigInt(i.totalVnd), 0n)
  const pendingValueVnd = pendingBig.toString()
  const eligibleCount = pendingItems.filter((i) => i.canApprove).length
  const resolvedCount = visibleRows.length - pendingItems.length
  const pendingPct = visibleRows.length ? Math.round((100 * pendingItems.length) / visibleRows.length) : null

  const byWarehouse = new Map<string, bigint>()
  for (const item of pendingItems) {
    const key = item.warehouseName || t("Unassigned", "Chưa phân kho")
    byWarehouse.set(key, (byWarehouse.get(key) ?? 0n) + BigInt(item.totalVnd))
  }
  const warehouseEntries = [...byWarehouse.entries()].sort((a, b) => (b[1] > a[1] ? 1 : b[1] < a[1] ? -1 : 0))
  const topWarehouses =
    warehouseEntries.length > 4
      ? [
          ...warehouseEntries.slice(0, 4),
          [
            t("Other warehouses", "Kho khác"),
            warehouseEntries.slice(4).reduce((sum, [, val]) => sum + val, 0n),
          ] as [string, bigint],
        ]
      : warehouseEntries
  const warehouseSegments = topWarehouses.map(([name, val], i) => {
    const weight = pendingBig > 0n && val > 0n ? Math.max(1, Number((val * 1000n) / pendingBig)) : 0
    return {
      key: name,
      label: name,
      value: weight,
      weight,
      displayValue: formatVnd(val, locale),
      tone: WAREHOUSE_TONES[i % WAREHOUSE_TONES.length],
    }
  })

  return (
    <>
      <Results query={query}>
        <section
          className="ap-summary proc-summary-band"
          aria-label={t("Approval queue summary", "Tóm tắt hàng đợi phê duyệt")}
        >
          <div className="frame">
            <h2>
              <ChartPie aria-hidden="true" />
              {t("Status (page)", "Trạng thái (trang)")}
            </h2>
            <div className="ap-inset">
              <StatusDonut
                centerValue={pendingPct === null ? "—" : `${pendingPct}%`}
                centerLabel={t("Pending", "Chờ duyệt")}
                emptyLabel={t("No items", "Không có mục")}
                segments={[
                  { key: "pending", label: t("Pending", "Chờ duyệt"), count: pendingItems.length, tone: 0 },
                  { key: "approved", label: t("Approved", "Đã duyệt"), count: approvedItems.length, tone: 1 },
                  { key: "rejected", label: t("Rejected", "Từ chối"), count: rejectedItems.length, tone: 2 },
                  {
                    key: "invalidated",
                    label: t("Invalidated", "Hủy hiệu lực"),
                    count: invalidatedItems.length,
                    tone: 5,
                  },
                ]}
              />
            </div>
          </div>

          <div className="frame">
            <h2>
              <Wallet aria-hidden="true" />
              {t("Pending value (page)", "Giá trị chờ duyệt (trang)")}
            </h2>
            <div className="ap-inset ap-value">
              <div>
                <strong data-testid="exact-total-vnd">{formatVnd(pendingValueVnd, locale)}</strong>
                <small className="muted">
                  {pendingItems.length} {t("pending orders", "đơn chờ duyệt")} · {t("integer VND", "số nguyên VND")}
                </small>
              </div>
              <ProportionalBar
                label={t("Pending value by warehouse", "Giá trị chờ duyệt theo kho")}
                locale={locale}
                emptyLabel={t("No pending value on page", "Không có giá trị chờ duyệt")}
                segments={warehouseSegments}
              />
            </div>
          </div>

          <div className="frame">
            <h2>
              <ChartNoAxesCombined aria-hidden="true" />
              {t("Approval readiness (page)", "Sẵn sàng phê duyệt (trang)")}
            </h2>
            <div className="ap-inset ap-progress">
              {pendingItems.length > 0 ? (
                <ProgressGauge
                  numerator={eligibleCount}
                  denominator={pendingItems.length}
                  label={t("Eligible", "Đủ điều kiện")}
                  emptyLabel={t("No approvals", "Chưa có yêu cầu")}
                  caption={
                    <>
                      <b>
                        {eligibleCount} / {pendingItems.length}
                      </b>{" "}
                      {t("eligible to approve", "đủ điều kiện duyệt")}
                    </>
                  }
                />
              ) : (
                <ProgressGauge
                  numerator={resolvedCount}
                  denominator={visibleRows.length}
                  label={t("Resolved", "Đã xử lý")}
                  emptyLabel={t("No approvals", "Chưa có yêu cầu")}
                  caption={
                    <>
                      <b>
                        {resolvedCount} / {visibleRows.length}
                      </b>{" "}
                      {t("resolved on page", "đã xử lý trên trang")}
                    </>
                  }
                />
              )}
            </div>
          </div>
        </section>

        {visibleRows.length > 0 ? (
          <div className="stack">
            {visibleRows.map((item) => {
              const totalSteps = Math.max(1, item.requiredApprovals)
              return (
                <article className="proc-card" key={item.stepId}>
                  <div className="between">
                    <div className="row">
                      <Link className="link" href={"/purchase-orders/" + item.purchaseOrderId}>
                        <strong>{item.poNo}</strong>
                      </Link>
                      <Status value={item.status} />
                      <Badge tone="neutral">
                        {t("Step", "Bước")} {item.stepNo} / {item.requiredApprovals} ({roleLabel(item.requiredRole)})
                      </Badge>
                    </div>
                    <strong className="numeric">{formatVnd(item.totalVnd, locale)}</strong>
                  </div>

                  <div className="small muted">
                    {item.supplierName} · {item.warehouseName} · rev #{item.revisionNo}
                    {item.submittedAt ? ` · ${date(item.submittedAt)}` : ""}
                  </div>

                  <ol className="ap-steps proc-steps" aria-label={t("Approval steps", "Các bước phê duyệt")}>
                    {Array.from({ length: totalSteps }, (_, idx) => {
                      const stepNum = idx + 1
                      let stepClass = ""
                      let stepIcon: ReactNode = stepNum
                      let stepCaption = t("Upcoming", "Tiếp theo")
                      const stepDone =
                        item.status === "APPROVED" ? stepNum <= item.stepNo : stepNum <= item.completedApprovals
                      if (stepDone) {
                        stepClass = "done"
                        stepIcon = <Check size={14} aria-hidden="true" />
                        stepCaption = t("Completed", "Hoàn tất")
                      } else if (stepNum === item.stepNo) {
                        if (item.status === "REJECTED" || item.status === "INVALIDATED") {
                          stepClass = "rejected"
                          stepIcon = <XCircle size={14} aria-hidden="true" />
                        } else {
                          stepClass = "current"
                        }
                        stepCaption = roleLabel(item.requiredRole)
                      }
                      return (
                        <li className={stepClass} key={stepNum}>
                          <span>{stepIcon}</span>
                          <div>
                            <strong>
                              {t("Step", "Bước")} {stepNum}
                            </strong>
                            <small>{stepCaption}</small>
                          </div>
                        </li>
                      )
                    })}
                  </ol>

                  {item.blockReason && (
                    <div role="status" className="notice warning small row">
                      <ShieldAlert size={15} aria-hidden="true" />
                      <span>
                        {reason(item.blockReason, t) ?? item.blockReason} ({item.blockReason})
                      </span>
                    </div>
                  )}

                  <div className="between">
                    <span className="proc-mono muted">
                      {t("Snapshot", "Bản chụp")}: {item.snapshotHash.slice(0, 16)}…
                    </span>
                    <div className="row">
                      {item.status === "PENDING" && (
                        <>
                          <Button
                            variant="approve"
                            size="sm"
                            disabled={pending || !item.canApprove}
                            onClick={() => setSelected({ item, mode: "approve" })}
                          >
                            <CheckCircle2 />
                            {t("Approve", "Phê duyệt")}
                          </Button>
                          <Button
                            variant="danger"
                            size="sm"
                            disabled={pending}
                            onClick={() => setSelected({ item, mode: "reject" })}
                          >
                            <XCircle />
                            {t("Reject", "Từ chối")}
                          </Button>
                        </>
                      )}
                      <Button variant="outline" size="sm" asChild>
                        <Link href={"/purchase-orders/" + item.purchaseOrderId}>
                          {t("Open details", "Xem chi tiết")}
                        </Link>
                      </Button>
                    </div>
                  </div>
                </article>
              )
            })}
          </div>
        ) : (
          <Empty title={t("No approval items in this view", "Không có mục phê duyệt nào")} />
        )}
        {query.pager}
      </Results>

      {selected && (
        <Modal
          open
          onClose={() => !pending && setSelected(null)}
          title={
            selected.mode === "approve"
              ? t("Approve purchase order", "Phê duyệt đơn mua hàng")
              : t("Reject purchase order", "Từ chối đơn mua hàng")
          }
          description={`${selected.item.poNo} · ${formatVnd(selected.item.totalVnd, locale)} · rev #${selected.item.revisionNo}`}
        >
          <form
            className="stack"
            onSubmit={async (event) => {
              event.preventDefault()
              const fd = new FormData(event.currentTarget)
              const result = await save<PurchaseOrder>({
                path: "purchase-orders/" + selected.item.purchaseOrderId + "/" + selected.mode,
                version: selected.item.poVersion,
                body: {
                  snapshotHash: selected.item.snapshotHash,
                  reason: String(fd.get("reason") ?? "").trim(),
                },
              })
              if (result) {
                setSelected(null)
                notify(
                  selected.mode === "approve"
                    ? t("Approval recorded.", "Đã ghi nhận phê duyệt.")
                    : t("Purchase order rejected.", "Đã từ chối đơn mua hàng."),
                )
              }
            }}
          >
            <label className="field">
              {t("Reason", "Lý do")}
              <input name="reason" required maxLength={240} disabled={pending} />
            </label>
            {feedback}
            <div className="actions">
              <Button variant="outline" disabled={pending} onClick={() => setSelected(null)}>
                {t("Cancel", "Hủy")}
              </Button>
              <Button
                variant={selected.mode === "approve" ? "approve" : "destructive"}
                type="submit"
                disabled={pending}
              >
                {selected.mode === "approve"
                  ? t("Confirm approve", "Xác nhận duyệt")
                  : t("Confirm reject", "Xác nhận từ chối")}
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}
