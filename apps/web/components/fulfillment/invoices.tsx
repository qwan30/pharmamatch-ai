"use client"
import { useRef, useState } from "react"
import Link from "next/link"
import { AlertTriangle, ArrowUpRight, Plus, ShieldAlert } from "lucide-react"
import type {
  PurchaseOrder,
  ReconciliationIssue,
  SKU,
  Supplier,
  SupplierInvoice,
  SupplierInvoiceDetail,
} from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { formatVnd } from "@/lib/design/money"
import { Badge, Button, Empty, Modal, PageHeader, Status, Tabs } from "@/components/ui"
import { Results, useDirectory, useList, useResource, useSave } from "@/components/catalog/api"
import { InvoicePilot } from "./pilot"
import { Back, Confirm, Grid } from "@/components/catalog/shared"

const NO_PAYMENT_NOTICE = "Payment initiation: disabled (local simulation)"

export function InvoicesInbox() {
  const { t, w, actor, locale, date } = useApp()
  const [status, setStatus] = useState("")
  const [createOpen, setCreateOpen] = useState(false)
  const filters = { status }
  const canWrite =
    actor.roles.some((r) => ["Admin", "Finance"].includes(r)) || !!w.permissions?.includes("invoice.write")

  return (
    <>
      <PageHeader
        title={t("Supplier invoices", "Hóa đơn nhà cung cấp")}
        subtitle={t(
          "3-way reconciliation against PO snapshots and posted goods receipts. Integer VND only.",
          "Đối soát 3 bên với bản chụp PO và phiếu nhập kho đã ghi sổ. Chỉ dùng số nguyên VND.",
        )}
      >
        {canWrite && (
          <Button onClick={() => setCreateOpen(true)}>
            <Plus />
            {t("Record invoice", "Ghi nhận hóa đơn")}
          </Button>
        )}
      </PageHeader>

      <div role="status" className="notice warning row">
        <AlertTriangle size={16} aria-hidden="true" />
        <strong>{t(NO_PAYMENT_NOTICE, "Khởi tạo thanh toán: đã tắt (mô phỏng cục bộ)")}</strong>
      </div>

      <Tabs
        value={status}
        onChange={setStatus}
        items={[
          { value: "", label: t("All", "Tất cả") },
          { value: "DRAFT", label: t("Draft", "Nháp") },
          { value: "NEEDS_LINK", label: t("Needs PO link", "Cần liên kết đơn mua") },
          { value: "EXCEPTION", label: t("Has exceptions", "Có chênh lệch") },
          { value: "READY_FOR_ACCEPTANCE", label: t("Ready for acceptance", "Sẵn sàng chấp nhận") },
          { value: "ACCEPTED", label: t("Accepted", "Đã chấp nhận") },
          { value: "REJECTED", label: t("Rejected", "Từ chối") },
        ]}
      />

      <InvoicesTable key={JSON.stringify(filters)} filters={filters} locale={locale} date={date} />

      {createOpen && <CreateInvoiceModal onClose={() => setCreateOpen(false)} />}
    </>
  )
}

function InvoicesTable({
  filters,
  locale,
  date,
}: {
  filters: Record<string, string>
  locale: "en" | "vi"
  date: (iso: string) => string
}) {
  const { t } = useApp()
  const query = useList<SupplierInvoice>("invoices", filters)

  return (
    <Results query={query}>
      <Grid
        name={t("Supplier invoices", "Hóa đơn nhà cung cấp")}
        rows={query.rows}
        identify={(inv) => inv.id}
        columns={[
          [
            t("Invoice", "Hóa đơn"),
            (inv) => (
              <div>
                <Link className="link" href={"/invoices/" + inv.id}>
                  {inv.invoiceNo}
                </Link>
                <div className="small muted">{inv.supplierName}</div>
              </div>
            ),
          ],
          [t("Invoice date", "Ngày hóa đơn"), (inv) => inv.invoiceDate],
          [t("Status", "Trạng thái"), (inv) => <Status value={inv.status} />],
          [
            t("Blocking issues", "Lỗi chặn"),
            (inv) =>
              inv.blockingIssueCount > 0 ? (
                <Badge tone="danger">{inv.blockingIssueCount}</Badge>
              ) : (
                <Badge tone="success">0</Badge>
              ),
          ],
          [t("Total (VND)", "Tổng cộng (VND)"), (inv) => formatVnd(inv.totalVnd, locale), "number"],
          [t("Updated", "Cập nhật"), (inv) => date(inv.updatedAt)],
          [
            t("Action", "Thao tác"),
            (inv) => (
              <Link className="link row" href={"/invoices/" + inv.id}>
                {t("Reconcile", "Đối soát")}
                <ArrowUpRight size={15} />
              </Link>
            ),
          ],
        ]}
        empty={<Empty title={t("No supplier invoices yet", "Chưa có hóa đơn nhà cung cấp nào")} />}
      />
      {query.pager}
    </Results>
  )
}

function CreateInvoiceModal({ onClose }: { onClose: () => void }) {
  const { t, notify, go } = useApp()
  const suppliersQuery = useDirectory<Supplier>("suppliers", {}, true)
  const skusQuery = useDirectory<SKU>("catalog/skus", {}, true)
  const { save, pending, feedback } = useSave()
  const suppliers = suppliersQuery.data ?? []
  const [chosenSupplier, setChosenSupplier] = useState("")
  const supplierId = chosenSupplier || suppliers[0]?.id || ""
  const ordersQuery = useDirectory<PurchaseOrder>("purchase-orders", { supplierId }, !!supplierId)
  const orders = (ordersQuery.data ?? []).filter((po) =>
    ["DISPATCHED", "PARTIALLY_RECEIVED", "RECEIVED"].includes(po.status),
  )
  const skus = skusQuery.data ?? []
  const [lines, setLines] = useState([0])
  const nextLine = useRef(1)

  return (
    <Modal
      open
      onClose={() => !pending && onClose()}
      title={t("Record supplier invoice", "Ghi nhận hóa đơn nhà cung cấp")}
      description={NO_PAYMENT_NOTICE}
    >
      <form
        className="stack"
        onSubmit={async (event) => {
          event.preventDefault()
          const fd = new FormData(event.currentTarget)
          const poId = String(fd.get("purchaseOrderId") ?? "").trim()
          const created = await save<SupplierInvoiceDetail>({
            path: "invoices",
            body: {
              supplierId: String(fd.get("supplierId") ?? ""),
              purchaseOrderId: poId || null,
              invoiceNo: String(fd.get("invoiceNo") ?? "").trim(),
              invoiceDate: String(fd.get("invoiceDate") ?? "").trim(),
              shippingVnd: String(fd.get("shippingVnd") ?? "0").trim() || "0",
              notes: String(fd.get("notes") ?? "").trim() || null,
              lines: lines.map((line) => ({
                skuId: String(fd.get(`skuId-${line}`) ?? ""),
                billedPacks: Number(fd.get(`billedPacks-${line}`)),
                unitPriceVnd: String(fd.get(`unitPriceVnd-${line}`) ?? "").trim(),
                taxBps: Number(fd.get(`taxBps-${line}`)),
                discountVnd: String(fd.get(`discountVnd-${line}`) ?? "").trim() || "0",
              })),
            },
          })
          if (created) {
            notify(t("Supplier invoice recorded.", "Đã ghi nhận hóa đơn nhà cung cấp."))
            onClose()
            go("/invoices/" + created.invoice.id)
          }
        }}
      >
        <div className="fields">
          <label className="field">
            {t("Supplier", "Nhà cung cấp")}
            <select name="supplierId" required value={supplierId} onChange={(event) => setChosenSupplier(event.target.value)} disabled={pending || !suppliers.length}>
              {suppliers.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            {t("Purchase order (optional)", "Đơn mua hàng (tùy chọn)")}
            <select name="purchaseOrderId" key={supplierId} disabled={pending}>
              <option value="">{t("None", "Không liên kết")}</option>
              {orders.map((po) => (
                <option key={po.id} value={po.id}>
                  {po.poNo} · {po.supplierName}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="fields">
          <label className="field">
            {t("Invoice number", "Số hóa đơn")}
            <input name="invoiceNo" required maxLength={80} placeholder="INV-2026-0001" disabled={pending} />
          </label>
          <label className="field">
            {t("Invoice date", "Ngày hóa đơn")}
            <input type="date" name="invoiceDate" required disabled={pending} />
          </label>
          <label className="field">
            {t("Shipping (VND)", "Vận chuyển (VND)")}
            <input name="shippingVnd" defaultValue="0" pattern="^\d+$" disabled={pending} />
          </label>
        </div>
        {lines.map((line, index) => (
          <div className="fulfill-line-card" key={line}>
            <div className="between">
              <strong>{t("Invoice line", "Dòng hóa đơn")} {index + 1}</strong>
              {lines.length > 1 && (
                <Button size="sm" variant="outline" disabled={pending} onClick={() => setLines(lines.filter((id) => id !== line))}>
                  {t("Remove line", "Xóa dòng")}
                </Button>
              )}
            </div>
            <div className="fields">
              <label className="field">
                SKU
                <select name={`skuId-${line}`} required disabled={pending || !skus.length}>
                  {skus.map((sku) => (
                    <option key={sku.id} value={sku.id}>
                      {sku.skuCode} · {sku.brand}
                    </option>
                ))}
              </select>
            </label>
            <label className="field">
              {t("Billed packs", "Số hộp xuất hóa đơn")}
              <input type="number" name={`billedPacks-${line}`} min={1} max={1_000_000} defaultValue={1} required disabled={pending} />
            </label>
            <label className="field">
              {t("Unit price (VND)", "Đơn giá (VND)")}
              <input name={`unitPriceVnd-${line}`} required pattern="^\d+$" placeholder="100000" disabled={pending} />
            </label>
            <label className="field">
              {t("Tax (bps)", "Thuế (bps)")}
              <input type="number" name={`taxBps-${line}`} min={0} max={10000} defaultValue={500} required disabled={pending} />
            </label>
            <label className="field">
              {t("Line discount (VND)", "Chiết khấu dòng (VND)")}
              <input name={`discountVnd-${line}`} defaultValue="0" pattern="^\d+$" disabled={pending} />
            </label>
          </div>
        </div>
        ))}
        <Button variant="outline" disabled={pending || lines.length >= 200} onClick={() => setLines([...lines, nextLine.current++])}>
          {t("Add line", "Thêm dòng")}
        </Button>
        <label className="field">
          {t("Notes", "Ghi chú")}
          <input name="notes" maxLength={240} disabled={pending} />
        </label>
        {feedback}
        <div className="actions">
          <Button variant="outline" disabled={pending} onClick={onClose}>
            {t("Cancel", "Hủy")}
          </Button>
          <Button type="submit" disabled={pending || !suppliers.length || !skus.length}>
            {t("Save invoice", "Lưu hóa đơn")}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function ReconcileInvoiceModal({ invoice, onClose }: { invoice: SupplierInvoice; onClose: () => void }) {
  const { t, notify } = useApp()
  const orders = useDirectory<PurchaseOrder>("purchase-orders", { supplierId: invoice.supplierId }, true)
  const { save, pending, feedback } = useSave()
  const eligible = (orders.data ?? []).filter((po) =>
    ["DISPATCHED", "PARTIALLY_RECEIVED", "RECEIVED"].includes(po.status),
  )

  return (
    <Modal open onClose={() => !pending && onClose()} title={t("Run 3-way reconcile", "Chạy đối soát 3 bên")}>
      <form
        className="stack"
        onSubmit={async (event) => {
          event.preventDefault()
          const purchaseOrderId = String(new FormData(event.currentTarget).get("purchaseOrderId") ?? "")
          const saved = await save<SupplierInvoiceDetail>({
            path: "invoices/" + invoice.id + "/reconcile",
            version: invoice.version,
            body: purchaseOrderId ? { purchaseOrderId } : {},
          })
          if (saved) {
            onClose()
            notify(t("Reconciliation updated.", "Đã cập nhật đối soát."))
          }
        }}
      >
        <label className="field">
          {t("Purchase order", "Đơn mua hàng")}
          <select name="purchaseOrderId" defaultValue="" required={!invoice.purchaseOrderId} disabled={pending}>
            <option value="">{invoice.purchaseOrderId ? t("Use linked order", "Dùng đơn đã liên kết") : t("Choose an order", "Chọn đơn mua")}</option>
            {eligible.map((po) => <option key={po.id} value={po.id}>{po.poNo}</option>)}
          </select>
        </label>
        {feedback}
        <div className="actions">
          <Button variant="outline" disabled={pending} onClick={onClose}>{t("Cancel", "Hủy")}</Button>
          <Button type="submit" disabled={pending || (!invoice.purchaseOrderId && eligible.length === 0)}>
            {t("Run reconciliation", "Đối soát")}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export function InvoiceDetailView({ id }: { id: string }) {
  const { t, w, actor, locale, date, notify } = useApp()
  const query = useResource<SupplierInvoiceDetail>("invoices/" + id)
  const [resolving, setResolving] = useState<ReconciliationIssue | null>(null)
  const [reconciling, setReconciling] = useState(false)
  const { save, pending, feedback } = useSave()

  const detail = query.data?.data
  const inv = detail?.invoice
  const canWrite =
    actor.roles.some((r) => ["Admin", "Finance"].includes(r)) || !!w.permissions?.includes("invoice.write")
  const canApprove =
    actor.roles.some((r) => ["Admin", "Finance"].includes(r)) || !!w.permissions?.includes("invoice.approve")
  const actionable = inv && ["DRAFT", "NEEDS_LINK", "EXCEPTION", "READY_FOR_ACCEPTANCE"].includes(inv.status)

  return (
    <>
      <Back href="/invoices">{t("Supplier invoices", "Hóa đơn nhà cung cấp")}</Back>
      <Results query={query}>
        {detail && inv && (
          <>
            <PageHeader
              title={inv.invoiceNo + " · " + inv.supplierName}
              subtitle={
                <span>
                  {inv.invoiceDate} · v{inv.version} <Status value={inv.status} />
                </span>
              }
            >
              {canWrite && actionable && (
                <Button variant="outline" size="sm" onClick={() => setReconciling(true)}>
                  {t("Run 3-way reconcile", "Chạy đối soát 3 bên")}
                </Button>
              )}
              {canApprove &&
                inv.status === "READY_FOR_ACCEPTANCE" &&
                inv.blockingIssueCount === 0 && (
                <Confirm
                  label={t("Accept invoice", "Chấp nhận hóa đơn")}
                  target={inv.invoiceNo}
                  path={"invoices/" + inv.id + "/accept"}
                  version={inv.version}
                  description={t(
                    "Accept this reconciled invoice for accounting records. Payment initiation remains disabled.",
                    "Chấp nhận hóa đơn đã đối soát để lưu kế toán. Khởi tạo thanh toán vẫn tắt.",
                  )}
                  reason
                />
              )}
              {canApprove && actionable && (
                <Confirm
                  label={t("Reject invoice", "Từ chối hóa đơn")}
                  target={inv.invoiceNo}
                  path={"invoices/" + inv.id + "/reject"}
                  version={inv.version}
                  description={t("Reject this supplier invoice.", "Từ chối hóa đơn nhà cung cấp này.")}
                  danger
                  reason
                />
              )}
            </PageHeader>
            {canWrite && inv.status === "ACCEPTED" && <InvoicePilot id={id} />}
            {reconciling && <ReconcileInvoiceModal invoice={inv} onClose={() => setReconciling(false)} />}

            <div role="status" className="notice warning row">
              <AlertTriangle size={16} aria-hidden="true" />
              <strong>{NO_PAYMENT_NOTICE}</strong>
            </div>

            {inv.blockingIssueCount > 0 && (
              <div role="alert" className="notice danger row">
                <ShieldAlert size={16} aria-hidden="true" />
                <span>
                  {t(
                    `${inv.blockingIssueCount} blocking reconciliation issue(s) must be resolved before acceptance.`,
                    `Còn ${inv.blockingIssueCount} lỗi đối soát chặn cần xử lý trước khi chấp nhận hóa đơn.`,
                  )}
                </span>
              </div>
            )}

            <section className="panel stack">
              <h2>{t("Invoice summary (integer VND)", "Tổng hợp hóa đơn (số nguyên VND)")}</h2>
              <dl className="master-details">
                <div>
                  <dt>{t("Purchase order", "Đơn mua hàng")}</dt>
                  <dd>
                    {inv.purchaseOrderId ? (
                      <Link className="link" href={"/purchase-orders/" + inv.purchaseOrderId}>
                        {inv.purchaseOrderId.slice(0, 8)}…
                      </Link>
                    ) : (
                      "—"
                    )}
                  </dd>
                </div>
                <div>
                  <dt>{t("Subtotal", "Tạm tính")}</dt>
                  <dd className="numeric">{formatVnd(inv.subtotalVnd, locale)}</dd>
                </div>
                <div>
                  <dt>{t("Discount", "Chiết khấu")}</dt>
                  <dd className="numeric">{formatVnd(inv.discountVnd, locale)}</dd>
                </div>
                <div>
                  <dt>{t("Tax", "Thuế")}</dt>
                  <dd className="numeric">{formatVnd(inv.taxVnd, locale)}</dd>
                </div>
                <div>
                  <dt>{t("Shipping", "Vận chuyển")}</dt>
                  <dd className="numeric">{formatVnd(inv.shippingVnd, locale)}</dd>
                </div>
                <div>
                  <dt>{t("Total (VND)", "Tổng cộng (VND)")}</dt>
                  <dd className="numeric">
                    <strong>{formatVnd(inv.totalVnd, locale)}</strong>
                  </dd>
                </div>
                <div>
                  <dt>{t("Accepted at", "Thời điểm chấp nhận")}</dt>
                  <dd>{inv.acceptedAt ? date(inv.acceptedAt) : "—"}</dd>
                </div>
              </dl>
            </section>

            <section className="panel stack">
              <h2>{t("3-way reconciliation issues", "Chênh lệch đối soát 3 bên")}</h2>
              <Grid
                name={t("Reconciliation issues", "Chênh lệch đối soát")}
                rows={detail.issues}
                identify={(issue) => issue.id}
                columns={[
                  [
                    t("Issue", "Mã lỗi"),
                    (issue) => (
                      <div>
                        <strong className="fulfill-mono">{issue.issueCode}</strong>
                        <div className="small muted">{issue.detail}</div>
                      </div>
                    ),
                  ],
                  [t("Severity", "Mức độ"), (issue) => <Status value={issue.severity} />],
                  [
                    t("Policy", "Chính sách"),
                    (issue) =>
                      issue.waivable ? (
                        <Badge tone="neutral">{t("Waivable", "Có thể miễn trừ")}</Badge>
                      ) : (
                        <Badge tone="danger">{t("Non-waivable", "Không thể miễn trừ")}</Badge>
                      ),
                  ],
                  [t("Status", "Trạng thái"), (issue) => <Status value={issue.status} />],
                  [
                    t("Expected / Actual", "Kỳ vọng / Thực tế"),
                    (issue) => `${issue.expectedValue ?? "—"} / ${issue.actualValue ?? "—"}`,
                  ],
                  [
                    t("Resolution", "Xử lý"),
                    (issue) => {
                      if (issue.status !== "OPEN") return issue.resolutionReason || "—"
                      if (!issue.waivable) {
                        return (
                          <span className="small muted">
                            {t("Non-waivable blocker — fix source record", "Lỗi chặn — phải sửa dữ liệu gốc")}
                          </span>
                        )
                      }
                      return canApprove ? (
                        <Button size="sm" variant="outline" onClick={() => setResolving(issue)}>
                          {t("Resolve", "Xử lý")}
                        </Button>
                      ) : (
                        "—"
                      )
                    },
                  ],
                ]}
                empty={<Empty title={t("No reconciliation issues", "Không có chênh lệch đối soát")} />}
              />
            </section>

            <section className="panel stack">
              <h2>{t("Invoice lines", "Chi tiết dòng hóa đơn")}</h2>
              <Grid
                name={t("Supplier invoice lines", "Dòng hóa đơn nhà cung cấp")}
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
                  [t("Billed packs", "Số hộp"), (line) => line.billedPacks, "number"],
                  [t("Unit price", "Đơn giá"), (line) => formatVnd(line.unitPriceVnd, locale), "number"],
                  [t("Tax", "Thuế"), (line) => formatVnd(line.lineTaxVnd, locale), "number"],
                  [t("Line total", "Thành tiền"), (line) => formatVnd(line.lineTotalVnd, locale), "number"],
                ]}
              />
            </section>

            {detail.allocations.length > 0 && (
              <section className="panel stack">
                <h2>{t("Receipt allocations", "Phân bổ theo phiếu nhập kho")}</h2>
                <Grid
                  name={t("Invoice receipt allocations", "Phân bổ phiếu nhập")}
                  rows={detail.allocations}
                  identify={(a) => a.id}
                  columns={[
                    [t("Invoice line", "Dòng hóa đơn"), (a) => <span className="fulfill-mono">{a.invoiceLineId.slice(0, 8)}</span>],
                    [t("PO line", "Dòng PO"), (a) => <span className="fulfill-mono">{a.poLineId.slice(0, 8)}</span>],
                    [t("Receipt line", "Dòng nhập kho"), (a) => <span className="fulfill-mono">{a.receiptLineId.slice(0, 8)}</span>],
                    [t("Allocated packs", "Số hộp phân bổ"), (a) => a.allocatedPacks, "number"],
                  ]}
                />
              </section>
            )}

            {resolving && (
              <Modal
                open
                onClose={() => !pending && setResolving(null)}
                title={t("Resolve reconciliation issue", "Xử lý chênh lệch đối soát")}
                description={`${resolving.issueCode} · ${resolving.detail}`}
              >
                <form
                  className="stack"
                  onSubmit={async (event) => {
                    event.preventDefault()
                    const fd = new FormData(event.currentTarget)
                    const result = await save<SupplierInvoiceDetail>({
                      path: "invoices/" + inv.id + "/issues/" + resolving.id + "/resolve",
                      version: inv.version,
                      body: {
                        action: String(fd.get("action") ?? "WAIVE"),
                        reason: String(fd.get("reason") ?? "").trim(),
                      },
                    })
                    if (result) {
                      setResolving(null)
                      notify(t("Reconciliation issue resolved.", "Đã xử lý chênh lệch đối soát."))
                    }
                  }}
                >
                  <label className="field">
                    {t("Resolution action", "Hành động xử lý")}
                    <select name="action" defaultValue="WAIVE" disabled={pending}>
                      <option value="WAIVE">{t("Waive variance", "Miễn trừ chênh lệch")}</option>
                      <option value="REJECT_INVOICE">{t("Reject invoice", "Từ chối hóa đơn")}</option>
                    </select>
                  </label>
                  <label className="field">
                    {t("Reason", "Lý do")}
                    <input name="reason" required maxLength={240} disabled={pending} />
                  </label>
                  {feedback}
                  <div className="actions">
                    <Button variant="outline" disabled={pending} onClick={() => setResolving(null)}>
                      {t("Cancel", "Hủy")}
                    </Button>
                    <Button type="submit" disabled={pending}>
                      {t("Confirm resolution", "Xác nhận xử lý")}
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
