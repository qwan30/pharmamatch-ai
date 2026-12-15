"use client"
import { useState } from "react"
import Link from "next/link"
import { AlertTriangle, ArrowUpRight, CheckCircle2, RotateCcw, Send, ShieldAlert, XCircle } from "lucide-react"
import type {
  DispatchPurchaseOrderResult,
  PurchaseOrder,
  PurchaseOrderDetail,
  PurchaseOrderRevision,
} from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { formatVnd } from "@/lib/design/money"
import { Badge, Button, Empty, Modal, PageHeader, Search, Status, Tabs } from "@/components/ui"
import { Results, useList, useResource, useSave } from "@/components/catalog/api"
import { Back, Confirm, Grid } from "@/components/catalog/shared"

const DEFAULT_SIM_BANNER_EN = "SIMULATION - no real supplier contacted"
const DEFAULT_SIM_BANNER_VI = "MÔ PHỎNG — Không liên hệ nhà cung cấp thực tế"

export function PurchaseOrdersInbox() {
  const { t, locale, date } = useApp()
  const simBanner = t(DEFAULT_SIM_BANNER_EN, DEFAULT_SIM_BANNER_VI)
  const [status, setStatus] = useState("")
  const [searchInput, setSearchInput] = useState("")
  const [q, setQ] = useState("")
  const filters = { status, q }

  return (
    <>
      <PageHeader
        title={t("Purchase orders", "Đơn mua hàng")}
        subtitle={t(
          "Immutable snapshots, separation-of-duties approvals, and simulated dispatch tracking.",
          "Bản chụp bất biến, phê duyệt tách biệt nhiệm vụ và theo dõi gửi đơn mô phỏng.",
        )}
      />

      <div role="status" className="notice warning row">
        <AlertTriangle size={16} aria-hidden="true" />
        <strong>{simBanner}</strong>
      </div>

      <Tabs
        value={status}
        onChange={setStatus}
        items={[
          { value: "", label: t("All", "Tất cả") },
          { value: "DRAFT", label: t("Draft", "Nháp") },
          { value: "SUBMITTED", label: t("Pending", "Chờ duyệt") },
          { value: "APPROVED", label: t("Approved", "Đã duyệt") },
          { value: "DISPATCH_PENDING", label: t("Dispatch pending", "Chờ gửi") },
          { value: "DISPATCHED", label: t("Dispatched", "Đã gửi") },
          { value: "PARTIALLY_RECEIVED", label: t("Partially received", "Nhận một phần") },
          { value: "RECEIVED", label: t("Received", "Đã nhận") },
          { value: "CLOSED", label: t("Closed", "Đã đóng") },
          { value: "REJECTED", label: t("Rejected", "Từ chối") },
          { value: "CANCELLED", label: t("Cancelled", "Đã hủy") },
        ]}
      />

      <form
        className="proc-filters"
        onSubmit={(event) => {
          event.preventDefault()
          setQ(searchInput.trim())
        }}
      >
        <Search
          placeholder={t("Search PO number or supplier…", "Tìm số PO hoặc nhà cung cấp…")}
          value={searchInput}
          onChange={(v) => {
            setSearchInput(v)
            if (!v) setQ("")
          }}
        />
        <Button variant="outline" onClick={() => setQ(searchInput.trim())}>
          {t("Apply", "Lọc")}
        </Button>
      </form>

      <OrdersTable key={JSON.stringify(filters)} filters={filters} locale={locale} date={date} />
    </>
  )
}

function OrdersTable({
  filters,
  locale,
  date,
}: {
  filters: Record<string, string>
  locale: "en" | "vi"
  date: (iso: string) => string
}) {
  const { t } = useApp()
  const query = useList<PurchaseOrder>("purchase-orders", filters)
  return (
    <Results query={query}>
      <Grid
        name={t("Purchase orders", "Đơn mua hàng")}
        rows={query.rows}
        identify={(po) => po.id}
        columns={[
          [
            "PO",
            (po) => (
              <div>
                <Link className="link" href={"/purchase-orders/" + po.id}>
                  {po.poNo}
                </Link>
                <div className="small muted">
                  {po.supplierName} · {po.warehouseName}
                </div>
              </div>
            ),
          ],
          [t("Status", "Trạng thái"), (po) => <Status value={po.status} />],
          [
            t("Approvals", "Phê duyệt"),
            (po) => `${po.completedApprovals} / ${po.requiredApprovals} · rev #${po.revisionNo}`,
          ],
          [t("Total (VND)", "Tổng cộng (VND)"), (po) => formatVnd(po.totalVnd, locale), "number"],
          [
            t("Simulated ref", "Mã gửi mô phỏng"),
            (po) => <span className="proc-mono">{po.externalRef || "—"}</span>,
          ],
          [t("Updated", "Cập nhật"), (po) => date(po.updatedAt)],
          [
            t("Action", "Thao tác"),
            (po) => (
              <Link className="link row" href={"/purchase-orders/" + po.id}>
                {t("Inspect", "Chi tiết")}
                <ArrowUpRight size={15} />
              </Link>
            ),
          ],
        ]}
        empty={<Empty title={t("No purchase orders yet", "Chưa có đơn mua hàng nào")} />}
      />
      {query.pager}
    </Results>
  )
}

export function PurchaseOrderDetailView({ id }: { id: string }) {
  const { t, w, actor, locale, date, notify } = useApp()
  const query = useResource<PurchaseOrderDetail>("purchase-orders/" + id)
  const revisionsQuery = useResource<PurchaseOrderRevision[]>("purchase-orders/" + id + "/revisions")
  const { save, pending, feedback } = useSave()
  const [decisionMode, setDecisionMode] = useState<"approve" | "reject" | null>(null)
  const [dispatchOpen, setDispatchOpen] = useState(false)

  const detail = query.data?.data
  const po = detail?.purchaseOrder
  const canBuy =
    actor.roles.some((r) => ["Admin", "Buyer"].includes(r)) ||
    !!w.permissions?.some((p) => p === "procurement.write" || p === "po.write")
  const canApproveRole =
    actor.roles.some((r) => ["Admin", "Approver"].includes(r)) ||
    !!w.permissions?.some((p) => p === "po.approve" || p === "procurement.approve")
  const selfBlocked = !!po && [po.createdBy, po.lastEditedBy, po.submittedBy].includes(actor.id)

  return (
    <>
      <Back href="/purchase-orders">{t("Purchase orders", "Đơn mua hàng")}</Back>
      <Results query={query}>
        {detail && po && (
          <>
            <PageHeader
              title={po.poNo + " · " + po.supplierName}
              subtitle={
                <span>
                  {po.warehouseName} · rev #{po.revisionNo} · v{po.version} <Status value={po.status} />
                </span>
              }
            >
              {canBuy && po.status === "DRAFT" && (
                <Confirm
                  label={t("Submit for approval", "Trình phê duyệt")}
                  target={po.poNo}
                  path={"purchase-orders/" + po.id + "/submit"}
                  version={po.version}
                  description={t(
                    "Freeze an immutable revision snapshot and open required approval steps.",
                    "Đóng băng bản chụp phiên bản bất biến và mở các bước phê duyệt theo chính sách.",
                  )}
                />
              )}
              {canApproveRole && po.status === "SUBMITTED" && (
                <>
                  <Button
                    variant="approve"
                    disabled={pending || selfBlocked}
                    onClick={() => setDecisionMode("approve")}
                  >
                    <CheckCircle2 />
                    {t("Approve", "Phê duyệt")}
                  </Button>
                  <Button variant="danger" disabled={pending} onClick={() => setDecisionMode("reject")}>
                    <XCircle />
                    {t("Reject", "Từ chối")}
                  </Button>
                </>
              )}
              {canBuy && ["SUBMITTED", "APPROVED", "REJECTED"].includes(po.status) && (
                <Confirm
                  label={t("Revise draft", "Mở bản sửa mới")}
                  target={po.poNo}
                  path={"purchase-orders/" + po.id + "/revise"}
                  version={po.version}
                  description={t(
                    "Create a new draft revision and invalidate any prior approvals.",
                    "Tạo phiên bản nháp mới và hủy hiệu lực các phê duyệt trước đó.",
                  )}
                  reason
                />
              )}
              {canBuy && ["APPROVED", "DISPATCH_PENDING"].includes(po.status) && (
                <Button disabled={pending} onClick={() => setDispatchOpen(true)}>
                  <Send />
                  {po.status === "DISPATCH_PENDING"
                    ? t("Reconcile dispatch", "Đối soát gửi đơn")
                    : t("Dispatch (Simulated)", "Gửi đơn (Mô phỏng)")}
                </Button>
              )}
              {canBuy && ["DISPATCHED", "PARTIALLY_RECEIVED", "RECEIVED"].includes(po.status) && (
                <Confirm
                  label={t("Close PO", "Đóng PO")}
                  target={po.poNo}
                  path={"purchase-orders/" + po.id + "/close"}
                  version={po.version}
                  description={t(
                    "Close this purchase order once all goods receipts, returns, and 3-way invoice reconciliations are settled.",
                    "Đóng đơn mua hàng sau khi hoàn tất phiếu nhập kho, trả hàng và đối soát hóa đơn 3 bên.",
                  )}
                  reason
                />
              )}
              {canBuy && ["DRAFT", "SUBMITTED", "APPROVED"].includes(po.status) && (
                <Confirm
                  label={t("Cancel PO", "Hủy PO")}
                  target={po.poNo}
                  path={"purchase-orders/" + po.id + "/cancel"}
                  version={po.version}
                  description={t("Cancel this purchase order.", "Hủy đơn mua hàng này.")}
                  danger
                  reason
                />
              )}
            </PageHeader>

            <div role="status" className="notice warning row">
              <AlertTriangle size={16} aria-hidden="true" />
              <strong>
                {(detail.simulationBanner || po.simulationBanner || DEFAULT_SIM_BANNER_EN) === DEFAULT_SIM_BANNER_EN
                  ? t(DEFAULT_SIM_BANNER_EN, DEFAULT_SIM_BANNER_VI)
                  : detail.simulationBanner || po.simulationBanner}
              </strong>
              {po.externalRef && (
                <Badge tone="info">
                  {t("Simulated ref", "Mã mô phỏng")}: {po.externalRef}
                </Badge>
              )}
            </div>

            {canApproveRole && po.status === "SUBMITTED" && selfBlocked && (
              <div role="alert" className="notice danger row">
                <ShieldAlert size={16} aria-hidden="true" />
                <span>
                  {t(
                    "Separation of duties: you created, edited, or submitted this PO and cannot self-approve it.",
                    "Tách biệt nhiệm vụ: bạn đã tạo, chỉnh sửa hoặc trình đơn này nên không thể tự phê duyệt.",
                  )}
                </span>
              </div>
            )}

            {feedback}

            <section className="panel stack">
              <h2>{t("Financial summary (integer VND)", "Tổng hợp tài chính (số nguyên VND)")}</h2>
              <dl className="master-details">
                <div>
                  <dt>{t("Subtotal", "Tạm tính")}</dt>
                  <dd className="numeric">{formatVnd(po.subtotalVnd, locale)}</dd>
                </div>
                <div>
                  <dt>{t("Discount", "Chiết khấu")}</dt>
                  <dd className="numeric">{formatVnd(po.discountVnd, locale)}</dd>
                </div>
                <div>
                  <dt>{t("Net total", "Tiền hàng sau CK")}</dt>
                  <dd className="numeric">{formatVnd(po.netTotalVnd, locale)}</dd>
                </div>
                <div>
                  <dt>{t("Tax", "Thuế")}</dt>
                  <dd className="numeric">{formatVnd(po.taxVnd, locale)}</dd>
                </div>
                <div>
                  <dt>{t("Shipping", "Vận chuyển")}</dt>
                  <dd className="numeric">{formatVnd(po.shippingVnd, locale)}</dd>
                </div>
                <div>
                  <dt>{t("Total (VND)", "Tổng cộng (VND)")}</dt>
                  <dd className="numeric">
                    <strong>{formatVnd(po.totalVnd, locale)}</strong>
                  </dd>
                </div>
                <div>
                  <dt>{t("Snapshot hash", "Mã băm bản chụp")}</dt>
                  <dd className="proc-mono">{po.snapshotHash}</dd>
                </div>
              </dl>
            </section>

            <section className="panel stack">
              <h2>{t("Order lines", "Chi tiết dòng đơn hàng")}</h2>
              <Grid
                name={t("Purchase order lines", "Dòng đơn mua hàng")}
                rows={detail.lines}
                identify={(line) => line.id}
                columns={[
                  [
                    "SKU",
                    (line) => (
                      <Link className="link" href={"/catalog/" + line.skuId}>
                        {line.skuCode} · {line.skuName}
                      </Link>
                    ),
                  ],
                  [t("Qty packs", "Số hộp"), (line) => `${line.qtyPacks} ${line.orderUnit}`, "number"],
                  [t("Unit price", "Đơn giá"), (line) => formatVnd(line.unitPriceVnd, locale), "number"],
                  [t("Tax", "Thuế"), (line) => formatVnd(line.lineTaxVnd, locale), "number"],
                  [t("Line total", "Thành tiền"), (line) => formatVnd(line.lineTotalVnd, locale), "number"],
                ]}
              />
            </section>

            <section className="panel stack">
              <h2>
                {t("Approval steps", "Các bước phê duyệt")} ({po.completedApprovals} / {po.requiredApprovals})
              </h2>
              <Grid
                name={t("Approval steps", "Các bước phê duyệt")}
                rows={detail.approvalSteps}
                identify={(s) => s.id}
                columns={[
                  [t("Step", "Bước"), (s) => "#" + s.stepNo],
                  [t("Required role", "Vai trò yêu cầu"), (s) => s.requiredRole],
                  [t("Status", "Trạng thái"), (s) => <Status value={s.status} />],
                  [t("Approver", "Người duyệt"), (s) => s.approverName || "—"],
                  [t("Reason", "Lý do"), (s) => s.reason || "—"],
                  [t("Decided", "Thời điểm"), (s) => (s.decidedAt ? date(s.decidedAt) : "—")],
                ]}
                empty={<Empty title={t("Submit draft to generate approval steps", "Trình duyệt để tạo các bước phê duyệt")} />}
              />
            </section>

            <section className="panel stack">
              <h2>{t("Simulated dispatch attempts", "Lịch sử gửi đơn mô phỏng")}</h2>
              <Grid
                name={t("Dispatch attempts", "Lần gửi đơn mô phỏng")}
                rows={detail.dispatchAttempts}
                identify={(a) => a.id}
                columns={[
                  [t("Status", "Trạng thái"), (a) => <Status value={a.status} />],
                  [t("Simulated ref", "Mã mô phỏng"), (a) => <span className="proc-mono">{a.externalRef || "—"}</span>],
                  [t("Simulation key", "Khóa mô phỏng"), (a) => <span className="proc-mono">{a.simulationKey}</span>],
                  [t("Error", "Lỗi"), (a) => a.errorCode || "—"],
                  [t("Time", "Thời điểm"), (a) => date(a.createdAt)],
                ]}
                empty={<Empty title={t("No dispatch attempts yet", "Chưa có lần gửi đơn nào")} />}
              />
            </section>

            {revisionsQuery.data?.data && revisionsQuery.data.data.length > 0 && (
              <section className="panel stack">
                <h2>
                  <RotateCcw size={16} aria-hidden="true" /> {t("Immutable revisions", "Lịch sử phiên bản bất biến")}
                </h2>
                <Grid
                  name={t("PO revisions", "Phiên bản PO")}
                  rows={revisionsQuery.data.data}
                  identify={(r) => r.id}
                  columns={[
                    [t("Revision", "Phiên bản"), (r) => "#" + r.revisionNo],
                    [t("Total (VND)", "Tổng cộng (VND)"), (r) => formatVnd(r.totalVnd, locale), "number"],
                    [t("Approvers", "Số người duyệt"), (r) => r.requiredApprovals, "number"],
                    [t("Snapshot hash", "Mã băm"), (r) => <span className="proc-mono">{r.snapshotHash.slice(0, 16)}…</span>],
                    [t("Created", "Thời điểm"), (r) => date(r.createdAt)],
                  ]}
                />
              </section>
            )}

            {decisionMode && (
              <Modal
                open
                onClose={() => !pending && setDecisionMode(null)}
                title={decisionMode === "approve" ? t("Approve purchase order", "Phê duyệt đơn mua hàng") : t("Reject purchase order", "Từ chối đơn mua hàng")}
                description={`${po.poNo} · ${formatVnd(po.totalVnd, locale)} · rev #${po.revisionNo}`}
              >
                <form
                  className="stack"
                  onSubmit={async (event) => {
                    event.preventDefault()
                    const fd = new FormData(event.currentTarget)
                    const result = await save<PurchaseOrder>({
                      path: "purchase-orders/" + po.id + "/" + decisionMode,
                      version: po.version,
                      body: {
                        snapshotHash: po.snapshotHash,
                        reason: String(fd.get("reason") ?? "").trim(),
                      },
                    })
                    if (result) {
                      setDecisionMode(null)
                      notify(
                        decisionMode === "approve"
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
                    <Button variant="outline" disabled={pending} onClick={() => setDecisionMode(null)}>
                      {t("Cancel", "Hủy")}
                    </Button>
                    <Button
                      variant={decisionMode === "approve" ? "approve" : "destructive"}
                      type="submit"
                      disabled={pending}
                    >
                      {decisionMode === "approve" ? t("Confirm approve", "Xác nhận duyệt") : t("Confirm reject", "Xác nhận từ chối")}
                    </Button>
                  </div>
                </form>
              </Modal>
            )}

            {dispatchOpen && (
              <Modal
                open
                onClose={() => !pending && setDispatchOpen(false)}
                title={t("Simulated supplier dispatch", "Gửi đơn nhà cung cấp (Mô phỏng)")}
                description={t(DEFAULT_SIM_BANNER_EN, DEFAULT_SIM_BANNER_VI)}
              >
                <form
                  className="stack"
                  onSubmit={async (event) => {
                    event.preventDefault()
                    const fd = new FormData(event.currentTarget)
                    const result = await save<DispatchPurchaseOrderResult>({
                      path: "purchase-orders/" + po.id + "/dispatch",
                      version: po.version,
                      body: {
                        reason: String(fd.get("reason") ?? "").trim(),
                      },
                    })
                    if (result) {
                      setDispatchOpen(false)
                      notify(t("Simulated dispatch completed.", "Hoàn tất gửi đơn mô phỏng."))
                    }
                  }}
                >
                  <p className="notice warning">{t(DEFAULT_SIM_BANNER_EN, DEFAULT_SIM_BANNER_VI)}</p>
                  <label className="field">
                    {t("Dispatch reason", "Lý do gửi đơn")}
                    <input name="reason" required maxLength={240} disabled={pending} />
                  </label>
                  {feedback}
                  <div className="actions">
                    <Button variant="outline" disabled={pending} onClick={() => setDispatchOpen(false)}>
                      {t("Cancel", "Hủy")}
                    </Button>
                    <Button type="submit" disabled={pending}>
                      {t("Confirm simulated dispatch", "Xác nhận gửi mô phỏng")}
                    </Button>
                  </div>
                </form>
              </Modal>
            )}
          </>
        )}
      </Results>
    </>
  )
}
