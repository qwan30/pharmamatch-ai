"use client"
import { useState } from "react"
import Link from "next/link"
import { ArrowUpRight, Plus } from "lucide-react"
import type {
  GoodsReceipt,
  GoodsReceiptDetail,
  GoodsReceiptLineInput,
  PurchaseOrder,
  PurchaseOrderDetail,
} from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { statuses } from "@/lib/labels"
import { Badge, Button, Empty, Modal, PageHeader, Status, Tabs } from "@/components/ui"
import { Results, useDirectory, useList, useResource, useSave } from "@/components/catalog/api"
import { Back, Confirm, Grid } from "@/components/catalog/shared"

function formatUnits(value: number, locale: "en" | "vi") {
  return new Intl.NumberFormat(locale === "en" ? "en-US" : "vi-VN").format(value)
}

export function ReceiptsInbox() {
  const { t, w, actor, locale, date } = useApp()
  const [status, setStatus] = useState("")
  const [warehouseId, setWarehouseId] = useState("")
  const [createOpen, setCreateOpen] = useState(false)
  const filters = { status, warehouseId }
  const canWrite =
    actor.roles.some((r) => ["Admin", "Warehouse"].includes(r)) || !!w.permissions?.includes("receiving.write")

  return (
    <>
      <PageHeader
        title={t("Goods receipts", "Phiếu nhập kho")}
        subtitle={t(
          "Receive dispatched purchase orders into FEFO lots with quarantine and inspection dispositions.",
          "Nhập kho từ đơn mua hàng đã gửi theo lô FEFO kèm trạng thái cách ly và kiểm định.",
        )}
      >
        {canWrite && (
          <Button onClick={() => setCreateOpen(true)}>
            <Plus />
            {t("Create receipt", "Tạo phiếu nhập")}
          </Button>
        )}
      </PageHeader>

      <Tabs
        value={status}
        onChange={setStatus}
        items={[
          { value: "", label: t("All", "Tất cả") },
          { value: "DRAFT", label: t("Draft", "Nháp") },
          { value: "POSTED", label: t("Posted", "Đã ghi sổ") },
          { value: "CANCELLED", label: t("Cancelled", "Đã hủy") },
        ]}
      />

      <div className="fulfill-filters">
        <select
          className="fulfill-select"
          aria-label={t("Warehouse", "Kho")}
          value={warehouseId}
          onChange={(e) => setWarehouseId(e.target.value)}
        >
          <option value="">{t("All warehouses", "Tất cả kho")}</option>
          {w.warehouses.map((wh) => (
            <option key={wh.id} value={wh.id}>
              {wh.name} ({wh.code})
            </option>
          ))}
        </select>
      </div>

      <ReceiptsTable key={JSON.stringify(filters)} filters={filters} locale={locale} date={date} />

      {createOpen && <CreateReceiptModal onClose={() => setCreateOpen(false)} />}
    </>
  )
}

function ReceiptsTable({
  filters,
  locale,
  date,
}: {
  filters: Record<string, string>
  locale: "en" | "vi"
  date: (iso: string) => string
}) {
  const { t } = useApp()
  const query = useList<GoodsReceipt>("goods-receipts", filters)

  return (
    <Results query={query}>
      <Grid
        name={t("Goods receipts", "Phiếu nhập kho")}
        rows={query.rows}
        identify={(r) => r.id}
        columns={[
          [
            t("Receipt", "Phiếu nhập"),
            (r) => (
              <div>
                <Link className="link" href={"/receiving/" + r.id}>
                  {r.receiptNo}
                </Link>
                <div className="small muted">{r.deliveryNoteRef || "—"}</div>
              </div>
            ),
          ],
          [
            "PO",
            (r) => (
              <Link className="link" href={"/purchase-orders/" + r.purchaseOrderId}>
                {r.poNo}
              </Link>
            ),
          ],
          [t("Warehouse", "Kho"), (r) => r.warehouseName],
          [t("Status", "Trạng thái"), (r) => <Status value={r.status} />],
          [t("Packs", "Số hộp"), (r) => formatUnits(r.totalReceivedPacks, locale), "number"],
          [
            t("Accepted / Quarantined", "Khả dụng / Cách ly"),
            (r) =>
              `${formatUnits(r.acceptedBaseUnits, locale)} / ${formatUnits(r.quarantinedBaseUnits, locale)}`,
            "number",
          ],
          [t("Updated", "Cập nhật"), (r) => date(r.updatedAt)],
          [
            t("Action", "Thao tác"),
            (r) => (
              <Link className="link row" href={"/receiving/" + r.id}>
                {t("Inspect", "Chi tiết")}
                <ArrowUpRight size={15} />
              </Link>
            ),
          ],
        ]}
        empty={<Empty title={t("No goods receipts yet", "Chưa có phiếu nhập kho nào")} />}
      />
      {query.pager}
    </Results>
  )
}

function CreateReceiptModal({ onClose }: { onClose: () => void }) {
  const { t, notify, go } = useApp()
  const ordersQuery = useDirectory<PurchaseOrder>("purchase-orders", {}, true)
  const eligible = (ordersQuery.data ?? []).filter((po) =>
    ["DISPATCHED", "PARTIALLY_RECEIVED"].includes(po.status),
  )
  const [selectedPoId, setSelectedPoId] = useState("")
  const [quantities, setQuantities] = useState<Record<string, number>>({})
  const poId = selectedPoId || eligible[0]?.id || ""
  const poDetailQuery = useResource<PurchaseOrderDetail>("purchase-orders/" + poId, {}, !!poId)
  const { save, pending, feedback } = useSave()

  const detail = poDetailQuery.data?.data

  return (
    <Modal
      open
      onClose={() => !pending && onClose()}
      title={t("Create goods receipt", "Tạo phiếu nhập kho")}
      description={t(
        "Record lot numbers, expiry dates, and initial inspection dispositions against a dispatched PO.",
        "Ghi nhận số lô, hạn dùng và trạng thái kiểm định ban đầu cho đơn mua hàng đã gửi.",
      )}
    >
      <form
        className="stack"
        onSubmit={async (event) => {
          event.preventDefault()
          if (!detail) return
          const fd = new FormData(event.currentTarget)
          const lines: GoodsReceiptLineInput[] = []
          for (const line of detail.lines) {
            const packs = Number(fd.get("packs_" + line.id) ?? 0)
            if (packs <= 0) continue
            lines.push({
              poLineId: line.id,
              receivedPacks: packs,
              lotNumber: String(fd.get("lot_" + line.id) ?? "").trim(),
              expiryDate: String(fd.get("exp_" + line.id) ?? "").trim(),
              disposition: String(fd.get("disp_" + line.id) ?? "ACCEPTED"),
              inspectionNote: String(fd.get("note_" + line.id) ?? "").trim() || null,
            })
          }
          const created = await save<GoodsReceiptDetail>({
            path: "goods-receipts",
            body: {
              purchaseOrderId: detail.purchaseOrder.id,
              warehouseId: detail.purchaseOrder.warehouseId,
              deliveryNoteRef: String(fd.get("deliveryNoteRef") ?? "").trim() || null,
              notes: String(fd.get("notes") ?? "").trim() || null,
              lines,
            },
          })
          if (created) {
            notify(t("Draft goods receipt created.", "Đã tạo phiếu nhập kho nháp."))
            onClose()
            go("/receiving/" + created.receipt.id)
          }
        }}
      >
        <label className="field">
          {t("Purchase order", "Đơn mua hàng")}
          <select
            name="purchaseOrderId"
            value={poId}
            onChange={(e) => setSelectedPoId(e.target.value)}
            required
            disabled={pending || !eligible.length}
          >
            {!eligible.length && (
              <option value="">{t("No dispatched POs available", "Chưa có PO đã gửi")}</option>
            )}
            {eligible.map((po) => (
              <option key={po.id} value={po.id}>
                {po.poNo} · {po.supplierName} ({po.warehouseName})
              </option>
            ))}
          </select>
        </label>

        <div className="fields">
          <label className="field">
            {t("Delivery note ref", "Số phiếu giao hàng")}
            <input name="deliveryNoteRef" maxLength={80} disabled={pending} />
          </label>
          <label className="field">
            {t("Notes", "Ghi chú")}
            <input name="notes" maxLength={240} disabled={pending} />
          </label>
        </div>

        {detail && (
          <div className="fulfill-lines">
            {detail.lines.map((line) => {
              const packs = quantities[line.id] ?? line.qtyPacks
              return (
                <div key={line.id} className="fulfill-line-card">
                  <strong>
                    {line.skuCode} · {line.skuName} ({t("Ordered", "Đặt")}: {line.qtyPacks} {line.orderUnit})
                  </strong>
                  <div className="fields">
                    <label className="field">
                      {t("Received packs", "Số hộp nhận")}
                      <input
                        type="number"
                        name={"packs_" + line.id}
                        min={0}
                        max={line.qtyPacks}
                        value={packs}
                        onChange={(event) => setQuantities({ ...quantities, [line.id]: Number(event.target.value) })}
                        required
                        disabled={pending}
                      />
                    </label>
                    <label className="field">
                      {t("Lot number", "Số lô")}
                      <input name={"lot_" + line.id} required maxLength={80} placeholder="LOT-26-A" disabled={pending || packs === 0} />
                    </label>
                    <label className="field">
                      {t("Expiry date", "Hạn sử dụng")}
                      <input type="date" name={"exp_" + line.id} required disabled={pending || packs === 0} />
                    </label>
                    <label className="field">
                      {t("Disposition", "Kiểm định")}
                      <select name={"disp_" + line.id} defaultValue="ACCEPTED" disabled={pending || packs === 0}>
                        <option value="ACCEPTED">{t("Accepted", "Đã nhận")}</option>
                        <option value="QUARANTINE">{t("Quarantine", "Cách ly")}</option>
                        <option value="REJECTED_AT_DOCK">{t("Rejected at dock", "Từ chối khi giao")}</option>
                      </select>
                    </label>
                    <label className="field">
                      {t("Inspection note", "Ghi chú kiểm định")}
                      <input name={"note_" + line.id} maxLength={240} disabled={pending || packs === 0} />
                    </label>
                  </div>
                </div>
              )
            })}
          </div>
        )}

        {feedback}
        <div className="actions">
          <Button variant="outline" disabled={pending} onClick={onClose}>
            {t("Cancel", "Hủy")}
          </Button>
          <Button type="submit" disabled={pending || !detail?.lines.some((line) => (quantities[line.id] ?? line.qtyPacks) > 0)}>
            {t("Save draft receipt", "Lưu phiếu nháp")}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export function ReceiptDetailView({ id }: { id: string }) {
  const { t, w, actor, locale, date } = useApp()
  const query = useResource<GoodsReceiptDetail>("goods-receipts/" + id)
  const detail = query.data?.data
  const receipt = detail?.receipt
  const canWrite =
    actor.roles.some((r) => ["Admin", "Warehouse"].includes(r)) || !!w.permissions?.includes("receiving.write")

  return (
    <>
      <Back href="/receipts">{t("Goods receipts", "Phiếu nhập kho")}</Back>
      <Results query={query}>
        {detail && receipt && (
          <>
            <PageHeader
              title={receipt.receiptNo + " · " + receipt.poNo}
              subtitle={
                <span>
                  {receipt.warehouseName} · v{receipt.version} <Status value={receipt.status} />{" "}
                  <Badge tone="neutral">
                    {t("PO", "Đơn mua")}:{" "}
                    {statuses[detail.poStatus]
                      ? t(statuses[detail.poStatus][0], statuses[detail.poStatus][1])
                      : detail.poStatus}
                  </Badge>
                </span>
              }
            >
              {canWrite && receipt.status === "DRAFT" && ["DISPATCHED", "PARTIALLY_RECEIVED"].includes(detail.poStatus) && (
                <Confirm
                  label={t("Post receipt", "Ghi sổ nhập kho")}
                  target={receipt.receiptNo}
                  path={"goods-receipts/" + receipt.id + "/post"}
                  version={receipt.version}
                  description={t(
                    "Post this receipt to create immutable FEFO lots and inventory ledger movements.",
                    "Ghi sổ phiếu nhập này để tạo lô FEFO và bút toán tồn kho bất biến.",
                  )}
                  reason
                />
              )}
              {canWrite && receipt.status === "DRAFT" && (
                <Confirm
                  label={t("Cancel draft", "Hủy bản nháp")}
                  target={receipt.receiptNo}
                  path={"goods-receipts/" + receipt.id + "/cancel"}
                  version={receipt.version}
                  description={t(
                    "Remove this draft from the pending receipts queue.",
                    "Bỏ bản nháp này khỏi danh sách phiếu nhập đang chờ.",
                  )}
                  reason
                />
              )}
            </PageHeader>

            <section className="panel stack">
              <h2>{t("Receipt summary", "Thông tin phiếu nhập")}</h2>
              <dl className="master-details">
                <div>
                  <dt>{t("Purchase order", "Đơn mua hàng")}</dt>
                  <dd>
                    <Link className="link" href={"/purchase-orders/" + receipt.purchaseOrderId}>
                      {receipt.poNo}
                    </Link>
                  </dd>
                </div>
                <div>
                  <dt>{t("Warehouse", "Kho")}</dt>
                  <dd>{receipt.warehouseName}</dd>
                </div>
                <div>
                  <dt>{t("Delivery note", "Phiếu giao hàng")}</dt>
                  <dd>{receipt.deliveryNoteRef || "—"}</dd>
                </div>
                <div>
                  <dt>{t("Received packs", "Tổng số hộp nhận")}</dt>
                  <dd className="numeric">{formatUnits(receipt.totalReceivedPacks, locale)}</dd>
                </div>
                <div>
                  <dt>{t("Accepted base units", "Đơn vị khả dụng")}</dt>
                  <dd className="numeric">{formatUnits(receipt.acceptedBaseUnits, locale)}</dd>
                </div>
                <div>
                  <dt>{t("Quarantined / Rejected", "Cách ly / Từ chối")}</dt>
                  <dd className="numeric">
                    {formatUnits(receipt.quarantinedBaseUnits, locale)} /{" "}
                    {formatUnits(receipt.rejectedBaseUnits, locale)}
                  </dd>
                </div>
                <div>
                  <dt>{t("Posted at", "Thời điểm ghi sổ")}</dt>
                  <dd>{receipt.postedAt ? date(receipt.postedAt) : "—"}</dd>
                </div>
              </dl>
            </section>

            <section className="panel stack">
              <h2>{t("Received lines & lots", "Chi tiết dòng nhập & số lô")}</h2>
              <Grid
                name={t("Goods receipt lines", "Dòng phiếu nhập kho")}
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
                  [t("Lot", "Số lô"), (line) => <span className="fulfill-mono">{line.lotNumber}</span>],
                  [t("Expiry", "Hạn dùng"), (line) => line.expiryDate],
                  [
                    t("Received packs", "Số hộp"),
                    (line) => `${formatUnits(line.receivedPacks, locale)} ${line.orderUnit}`,
                    "number",
                  ],
                  [t("Base units", "Đơn vị cơ sở"), (line) => formatUnits(line.baseUnits, locale), "number"],
                  [t("Disposition", "Kiểm định"), (line) => <Status value={line.disposition} />],
                  [t("Note", "Ghi chú"), (line) => line.inspectionNote || "—"],
                ]}
              />
            </section>
          </>
        )}
      </Results>
    </>
  )
}
