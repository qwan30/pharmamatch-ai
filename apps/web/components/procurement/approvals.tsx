"use client"
import { useState } from "react"
import Link from "next/link"
import { CheckCircle2, ShieldAlert, XCircle } from "lucide-react"
import type { ApprovalQueueItem, PurchaseOrder } from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { formatVnd } from "@/lib/design/money"
import { Badge, Button, Empty, Modal, PageHeader, Status, Tabs } from "@/components/ui"
import { Results, useList, useSave } from "@/components/catalog/api"
import { reason } from "@/components/catalog/reasons"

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
  const pendingItems = query.rows.filter((i) => i.status === "PENDING")
  const pendingValueVnd = pendingItems.reduce((sum, i) => sum + BigInt(i.totalVnd), BigInt(0)).toString()

  return (
    <>
      <Results query={query}>
        <div className="proc-summary">
          <div className="proc-metric">
            <div className="proc-metric-inner">
              <span className="small muted">{t("Pending steps (page)", "Bước chờ duyệt (trang)")}</span>
              <span className="proc-metric-value">{pendingItems.length}</span>
            </div>
          </div>
          <div className="proc-metric">
            <div className="proc-metric-inner">
              <span className="small muted">{t("Pending value (page, integer VND)", "Giá trị chờ duyệt (trang, VND)")}</span>
              <span className="proc-metric-value">{formatVnd(pendingValueVnd, locale)}</span>
            </div>
          </div>
          <div className="proc-metric">
            <div className="proc-metric-inner">
              <span className="small muted">{t("Eligible to approve", "Đủ điều kiện duyệt")}</span>
              <span className="proc-metric-value">{pendingItems.filter((i) => i.canApprove).length}</span>
            </div>
          </div>
        </div>

        {query.rows.length > 0 ? (
          <div className="stack">
            {query.rows.map((item) => (
              <article className="proc-card" key={item.stepId}>
                <div className="between">
                  <div className="row">
                    <Link className="link" href={"/purchase-orders/" + item.purchaseOrderId}>
                      <strong>{item.poNo}</strong>
                    </Link>
                    <Status value={item.status} />
                    <Badge tone="neutral">
                      {t("Step", "Bước")} {item.stepNo} / {item.requiredApprovals} ({item.requiredRole})
                    </Badge>
                  </div>
                  <strong className="numeric">{formatVnd(item.totalVnd, locale)}</strong>
                </div>

                <div className="small muted">
                  {item.supplierName} · {item.warehouseName} · rev #{item.revisionNo}
                  {item.submittedAt ? ` · ${date(item.submittedAt)}` : ""}
                </div>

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
            ))}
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
          title={selected.mode === "approve" ? t("Approve purchase order", "Phê duyệt đơn mua hàng") : t("Reject purchase order", "Từ chối đơn mua hàng")}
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
                {selected.mode === "approve" ? t("Confirm approve", "Xác nhận duyệt") : t("Confirm reject", "Xác nhận từ chối")}
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}
