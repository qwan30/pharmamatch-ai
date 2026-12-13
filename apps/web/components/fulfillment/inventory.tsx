"use client"
import { useState } from "react"
import Link from "next/link"
import { Plus, ShieldAlert } from "lucide-react"
import type {
  GoodsReceipt,
  GoodsReceiptDetail,
  InventoryAdjustment,
  InventoryLot,
  InventoryReturn,
  InventoryStockBalance,
  StockMovement,
} from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { Badge, Button, Empty, Modal, PageHeader, Search, Status, Tabs } from "@/components/ui"
import { Results, useDirectory, useList, useResource, useSave } from "@/components/catalog/api"
import { Confirm, Grid } from "@/components/catalog/shared"

function formatUnits(value: number, locale: "en" | "vi") {
  return new Intl.NumberFormat(locale === "en" ? "en-US" : "vi-VN").format(value)
}

export function InventoryWorkspace() {
  const { t, w, actor } = useApp()
  const [tab, setTab] = useState("stock")
  const [warehouseId, setWarehouseId] = useState("")
  const canWrite =
    actor.roles.some((r) => ["Admin", "Warehouse"].includes(r)) || !!w.permissions?.includes("inventory.write")
  const canApprove =
    actor.roles.some((r) => ["Admin", "Approver"].includes(r)) ||
    !!w.permissions?.includes("inventory.approve")

  return (
    <>
      <PageHeader
        title={t("Inventory ledger", "Sổ cái tồn kho")}
        subtitle={t(
          "FEFO lot balances, quarantine disposition governance, immutable stock movements, and SoD-approved adjustments & returns.",
          "Tồn kho theo lô FEFO, quản trị cách ly, sổ biến động bất biến và điều chỉnh/trả hàng có phê duyệt tách biệt nhiệm vụ.",
        )}
      />

      <Tabs
        value={tab}
        onChange={setTab}
        items={[
          { value: "stock", label: t("Stock summary", "Tổng hợp tồn kho") },
          { value: "lots", label: t("FEFO lots", "Lô FEFO") },
          { value: "movements", label: t("Movements", "Biến động kho") },
          { value: "adjustments", label: t("Adjustments", "Điều chỉnh") },
          { value: "returns", label: t("Returns", "Trả hàng NCC") },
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

      {tab === "stock" && <StockSummaryTab warehouseId={warehouseId} />}
      {tab === "lots" && <LotsTab warehouseId={warehouseId} canWrite={canWrite} />}
      {tab === "movements" && <MovementsTab warehouseId={warehouseId} />}
      {tab === "adjustments" && (
        <AdjustmentsTab warehouseId={warehouseId} canWrite={canWrite} canApprove={canApprove} />
      )}
      {tab === "returns" && <ReturnsTab canWrite={canWrite} canApprove={canApprove} />}
    </>
  )
}

function StockSummaryTab({ warehouseId }: { warehouseId: string }) {
  const { t, locale } = useApp()
  const [searchInput, setSearchInput] = useState("")
  const [q, setQ] = useState("")
  const filters = { warehouseId, q }

  return (
    <div className="stack">
      <form
        className="fulfill-filters"
        onSubmit={(event) => {
          event.preventDefault()
          setQ(searchInput.trim())
        }}
      >
        <Search
          placeholder={t("Search SKU code or name…", "Tìm mã hoặc tên SKU…")}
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
      <StockTable key={JSON.stringify(filters)} filters={filters} locale={locale} />
    </div>
  )
}

function StockTable({ filters, locale }: { filters: Record<string, string>; locale: "en" | "vi" }) {
  const { t } = useApp()
  const query = useList<InventoryStockBalance>("inventory/stock", filters)

  return (
    <Results query={query}>
      <Grid
        name={t("Inventory stock summary", "Tổng hợp tồn kho")}
        rows={query.rows}
        identify={(s) => s.warehouseId + ":" + s.skuId}
        columns={[
          [t("Warehouse", "Kho"), (s) => s.warehouseName],
          [
            "SKU",
            (s) => (
              <Link className="link" href={"/catalog/" + s.skuId}>
                {s.skuCode} · {s.skuName}
              </Link>
            ),
          ],
          [t("Physical", "Thực tế"), (s) => `${formatUnits(s.physicalBaseUnits, locale)} ${s.baseUnit}`, "number"],
          [t("Available", "Khả dụng"), (s) => formatUnits(s.availableBaseUnits, locale), "number"],
          [t("Quarantined", "Cách ly"), (s) => formatUnits(s.quarantinedBaseUnits, locale), "number"],
          [
            t("Expired / Damaged", "Hết hạn / Hỏng"),
            (s) => `${formatUnits(s.expiredBaseUnits, locale)} / ${formatUnits(s.damagedBaseUnits, locale)}`,
            "number",
          ],
          [t("Lots", "Số lô"), (s) => s.lotCount, "number"],
          [t("Earliest expiry", "Hạn gần nhất"), (s) => s.earliestExpiryDate || "—"],
        ]}
        empty={<Empty title={t("No stock balances yet", "Chưa có số dư tồn kho")} />}
      />
      {query.pager}
    </Results>
  )
}

function LotsTab({ warehouseId, canWrite }: { warehouseId: string; canWrite: boolean }) {
  const { t, locale, notify } = useApp()
  const [disposition, setDisposition] = useState("")
  const [nearExpiryDays, setNearExpiryDays] = useState("")
  const [editingLot, setEditingLot] = useState<InventoryLot | null>(null)
  const { save, pending, feedback } = useSave()
  const filters = { warehouseId, disposition, nearExpiryDays }

  return (
    <div className="stack">
      <div className="fulfill-filters">
        <select
          className="fulfill-select"
          aria-label={t("Disposition", "Kiểm định")}
          value={disposition}
          onChange={(e) => setDisposition(e.target.value)}
        >
          <option value="">{t("All dispositions", "Mọi trạng thái lô")}</option>
          <option value="AVAILABLE">{t("Available", "Khả dụng")}</option>
          <option value="QUARANTINE">{t("Quarantine", "Cách ly")}</option>
          <option value="EXPIRED">{t("Expired", "Hết hạn")}</option>
          <option value="DAMAGED">{t("Damaged", "Hư hỏng")}</option>
        </select>
        <select
          className="fulfill-select"
          aria-label={t("Near expiry window", "Cận hạn")}
          value={nearExpiryDays}
          onChange={(e) => setNearExpiryDays(e.target.value)}
        >
          <option value="">{t("Any expiry", "Mọi hạn dùng")}</option>
          <option value="30">{t("Expiring within 30 days", "Hết hạn trong 30 ngày")}</option>
          <option value="60">{t("Expiring within 60 days", "Hết hạn trong 60 ngày")}</option>
          <option value="90">{t("Expiring within 90 days", "Hết hạn trong 90 ngày")}</option>
        </select>
      </div>

      <LotsTable
        key={JSON.stringify(filters)}
        filters={filters}
        locale={locale}
        canWrite={canWrite}
        onEdit={setEditingLot}
      />

      {editingLot && (
        <Modal
          open
          onClose={() => !pending && setEditingLot(null)}
          title={t("Change lot disposition", "Đổi trạng thái kiểm định lô")}
          description={`${editingLot.lotNumber} · ${editingLot.skuCode} · v${editingLot.version}`}
        >
          <form
            className="stack"
            onSubmit={async (event) => {
              event.preventDefault()
              const fd = new FormData(event.currentTarget)
              const updated = await save<InventoryLot>({
                path: "inventory/lots/" + editingLot.id + "/disposition",
                version: editingLot.version,
                body: {
                  disposition: String(fd.get("disposition") ?? ""),
                  reason: String(fd.get("reason") ?? "").trim(),
                },
              })
              if (updated) {
                setEditingLot(null)
                notify(t("Lot disposition updated.", "Đã cập nhật trạng thái lô."))
              }
            }}
          >
            <label className="field">
              {t("Target disposition", "Trạng thái mới")}
              <select name="disposition" defaultValue={editingLot.disposition === "EXPIRED" ? "DAMAGED" : editingLot.disposition} disabled={pending}>
                {!editingLot.isExpired && editingLot.disposition !== "EXPIRED" && (
                  <option value="AVAILABLE">{t("Available", "Khả dụng")}</option>
                )}
                <option value="QUARANTINE">{t("Quarantine", "Cách ly")}</option>
                <option value="DAMAGED">{t("Damaged", "Hư hỏng")}</option>
              </select>
            </label>
            <label className="field">
              {t("Reason", "Lý do")}
              <input name="reason" required maxLength={240} disabled={pending} />
            </label>
            {feedback}
            <div className="actions">
              <Button variant="outline" disabled={pending} onClick={() => setEditingLot(null)}>
                {t("Cancel", "Hủy")}
              </Button>
              <Button type="submit" disabled={pending}>
                {t("Confirm change", "Xác nhận đổi")}
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  )
}

function LotsTable({
  filters,
  locale,
  canWrite,
  onEdit,
}: {
  filters: Record<string, string>
  locale: "en" | "vi"
  canWrite: boolean
  onEdit: (lot: InventoryLot) => void
}) {
  const { t } = useApp()
  const query = useList<InventoryLot>("inventory/lots", filters)

  return (
    <Results query={query}>
      <Grid
        name={t("FEFO inventory lots", "Danh sách lô FEFO")}
        rows={query.rows}
        identify={(l) => l.id}
        columns={[
          [t("Lot", "Số lô"), (l) => <span className="fulfill-mono">{l.lotNumber}</span>],
          [
            "SKU",
            (l) => (
              <Link className="link" href={"/catalog/" + l.skuId}>
                {l.skuCode} · {l.skuName}
              </Link>
            ),
          ],
          [t("Warehouse", "Kho"), (l) => l.warehouseName],
          [
            t("Expiry", "Hạn dùng"),
            (l) => (
              <span className="row">
                {l.expiryDate}
                {l.isExpired && <Badge tone="danger">{t("Expired", "Hết hạn")}</Badge>}
              </span>
            ),
          ],
          [t("Disposition", "Kiểm định"), (l) => <Status value={l.disposition} />],
          [t("Physical", "Thực tế"), (l) => formatUnits(l.physicalBaseUnits, locale), "number"],
          [t("Available", "Khả dụng"), (l) => formatUnits(l.availableBaseUnits, locale), "number"],
          [
            t("Action", "Thao tác"),
            (l) =>
              canWrite ? (
                <Button size="sm" variant="outline" onClick={() => onEdit(l)}>
                  {t("Change disposition", "Đổi kiểm định")}
                </Button>
              ) : (
                "—"
              ),
          ],
        ]}
        empty={<Empty title={t("No inventory lots match filters", "Không có lô tồn kho phù hợp")} />}
      />
      {query.pager}
    </Results>
  )
}

function MovementsTab({ warehouseId }: { warehouseId: string }) {
  const { locale, date } = useApp()
  const filters = { warehouseId }
  return <MovementsTable key={JSON.stringify(filters)} filters={filters} locale={locale} date={date} />
}

function MovementsTable({
  filters,
  locale,
  date,
}: {
  filters: Record<string, string>
  locale: "en" | "vi"
  date: (iso: string) => string
}) {
  const { t } = useApp()
  const query = useList<StockMovement>("inventory/movements", filters)

  return (
    <Results query={query}>
      <Grid
        name={t("Immutable stock movements", "Sổ biến động tồn kho bất biến")}
        rows={query.rows}
        identify={(m) => m.id}
        columns={[
          [t("Time", "Thời điểm"), (m) => date(m.createdAt)],
          [t("Movement", "Loại biến động"), (m) => <Badge tone="info">{m.movementType}</Badge>],
          [t("Delta", "Biến động"), (m) => (m.deltaBaseUnits > 0 ? "+" : "") + formatUnits(m.deltaBaseUnits, locale), "number"],
          [t("Balance after", "Số dư sau"), (m) => formatUnits(m.balanceAfterBaseUnits, locale), "number"],
          [
            t("Source", "Nguồn"),
            (m) => (
              <span className="fulfill-mono">
                {m.sourceType} · {m.sourceId.slice(0, 8)}
              </span>
            ),
          ],
          [t("Reason", "Lý do"), (m) => m.reason || "—"],
        ]}
        empty={<Empty title={t("No stock movements recorded yet", "Chưa có biến động tồn kho")} />}
      />
      {query.pager}
    </Results>
  )
}

function AdjustmentsTab({
  warehouseId,
  canWrite,
  canApprove,
}: {
  warehouseId: string
  canWrite: boolean
  canApprove: boolean
}) {
  const { t, actor, locale, date, notify } = useApp()
  const [status, setStatus] = useState("")
  const [createOpen, setCreateOpen] = useState(false)
  const lotsQuery = useDirectory<InventoryLot>("inventory/lots", {}, createOpen)
  const { save, pending, feedback } = useSave()
  const filters = { warehouseId, status }

  return (
    <div className="stack">
      <div className="between">
        <Tabs
          value={status}
          onChange={setStatus}
          items={[
            { value: "", label: t("All", "Tất cả") },
            { value: "PENDING", label: t("Pending", "Chờ duyệt") },
            { value: "APPROVED", label: t("Approved", "Đã duyệt") },
            { value: "REJECTED", label: t("Rejected", "Từ chối") },
          ]}
        />
        {canWrite && (
          <Button onClick={() => setCreateOpen(true)}>
            <Plus />
            {t("Request adjustment", "Yêu cầu điều chỉnh")}
          </Button>
        )}
      </div>

      <AdjustmentsTable
        key={JSON.stringify(filters)}
        filters={filters}
        actorId={actor.id}
        canApprove={canApprove}
        locale={locale}
        date={date}
      />

      {createOpen && (
        <Modal
          open
          onClose={() => !pending && setCreateOpen(false)}
          title={t("Request inventory adjustment", "Tạo yêu cầu điều chỉnh tồn kho")}
          description={t(
            "Adjustments require independent approval before posting to the stock ledger.",
            "Điều chỉnh tồn kho cần người phê duyệt độc lập trước khi ghi sổ.",
          )}
        >
          <form
            className="stack"
            onSubmit={async (event) => {
              event.preventDefault()
              const fd = new FormData(event.currentTarget)
              const lotId = String(fd.get("lotId") ?? "")
              const lot = (lotsQuery.data ?? []).find((l) => l.id === lotId)
              if (!lot) return
              const created = await save<InventoryAdjustment>({
                path: "inventory/adjustments",
                body: {
                  warehouseId: lot.warehouseId,
                  lotId: lot.id,
                  adjustmentType: String(fd.get("adjustmentType") ?? "COUNT_GAIN"),
                  deltaBaseUnits: Number(fd.get("deltaBaseUnits") ?? 0),
                  reason: String(fd.get("reason") ?? "").trim(),
                },
              })
              if (created) {
                setCreateOpen(false)
                notify(t("Adjustment submitted for approval.", "Đã gửi yêu cầu điều chỉnh chờ duyệt."))
              }
            }}
          >
            <label className="field">
              {t("Lot", "Lô hàng")}
              <select name="lotId" required disabled={pending || !(lotsQuery.data ?? []).length}>
                {(lotsQuery.data ?? []).map((lot) => (
                  <option key={lot.id} value={lot.id}>
                    {lot.lotNumber} · {lot.skuCode} ({lot.warehouseName}, {lot.physicalBaseUnits})
                  </option>
                ))}
              </select>
            </label>
            <div className="fields">
              <label className="field">
                {t("Adjustment type", "Loại điều chỉnh")}
                <select name="adjustmentType" defaultValue="COUNT_GAIN" disabled={pending}>
                  <option value="COUNT_GAIN">{t("Count gain", "Kiểm kê tăng")}</option>
                  <option value="COUNT_LOSS">{t("Count loss", "Kiểm kê giảm")}</option>
                  <option value="DAMAGE">{t("Damage write-off", "Hủy hàng hỏng")}</option>
                  <option value="CORRECTION">{t("Correction", "Điều chỉnh sai lệch")}</option>
                </select>
              </label>
              <label className="field">
                {t("Delta base units", "Chênh lệch đơn vị cơ sở")}
                <input type="number" name="deltaBaseUnits" required disabled={pending} />
              </label>
            </div>
            <label className="field">
              {t("Reason", "Lý do")}
              <input name="reason" required maxLength={240} disabled={pending} />
            </label>
            {feedback}
            <div className="actions">
              <Button variant="outline" disabled={pending} onClick={() => setCreateOpen(false)}>
                {t("Cancel", "Hủy")}
              </Button>
              <Button type="submit" disabled={pending || !(lotsQuery.data ?? []).length}>
                {t("Submit adjustment", "Gửi yêu cầu")}
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  )
}

function AdjustmentsTable({
  filters,
  actorId,
  canApprove,
  locale,
  date,
}: {
  filters: Record<string, string>
  actorId: string
  canApprove: boolean
  locale: "en" | "vi"
  date: (iso: string) => string
}) {
  const { t } = useApp()
  const query = useList<InventoryAdjustment>("inventory/adjustments", filters)

  return (
    <Results query={query}>
      <Grid
        name={t("Inventory adjustments", "Yêu cầu điều chỉnh tồn kho")}
        rows={query.rows}
        identify={(a) => a.id}
        columns={[
          [t("Lot", "Số lô"), (a) => <span className="fulfill-mono">{a.lotNumber}</span>],
          [t("Type", "Loại"), (a) => a.adjustmentType],
          [
            t("Delta", "Chênh lệch"),
            (a) => (a.deltaBaseUnits > 0 ? "+" : "") + formatUnits(a.deltaBaseUnits, locale),
            "number",
          ],
          [t("Status", "Trạng thái"), (a) => <Status value={a.status} />],
          [t("Reason", "Lý do"), (a) => a.reason],
          [t("Created", "Ngày tạo"), (a) => date(a.createdAt)],
          [
            t("Governance", "Phê duyệt"),
            (a) => {
              if (a.status !== "PENDING" || !canApprove) return a.decisionReason || "—"
              if (a.requestedBy === actorId) {
                return (
                  <Badge tone="danger">
                    <ShieldAlert size={13} aria-hidden="true" /> {t("SoD: self-approval blocked", "SoD: chặn tự duyệt")}
                  </Badge>
                )
              }
              return (
                <div className="row">
                  <Confirm
                    label={t("Approve", "Duyệt")}
                    target={a.lotNumber}
                    path={"inventory/adjustments/" + a.id + "/approve"}
                    version={a.version}
                    description={t("Approve and post this adjustment to the stock ledger.", "Phê duyệt và ghi sổ điều chỉnh này.")}
                    reason
                  />
                  <Confirm
                    label={t("Reject", "Từ chối")}
                    target={a.lotNumber}
                    path={"inventory/adjustments/" + a.id + "/reject"}
                    version={a.version}
                    description={t("Reject this adjustment request.", "Từ chối yêu cầu điều chỉnh này.")}
                    danger
                    reason
                  />
                </div>
              )
            },
          ],
        ]}
        empty={<Empty title={t("No inventory adjustments yet", "Chưa có yêu cầu điều chỉnh")} />}
      />
      {query.pager}
    </Results>
  )
}

function ReturnsTab({ canWrite, canApprove }: { canWrite: boolean; canApprove: boolean }) {
  const { t, actor, locale, date, notify } = useApp()
  const [status, setStatus] = useState("")
  const [createOpen, setCreateOpen] = useState(false)
  const receiptsQuery = useDirectory<GoodsReceipt>("goods-receipts", { status: "POSTED" }, createOpen)
  const [selectedReceipt, setSelectedReceipt] = useState("")
  const receiptId = selectedReceipt || receiptsQuery.data?.[0]?.id || ""
  const receiptDetail = useResource<GoodsReceiptDetail>("goods-receipts/" + receiptId, {}, createOpen && !!receiptId)
  const receiptLots = new Map<string, string>()
  for (const line of receiptDetail.data?.data.lines ?? []) {
    if (line.lotId) receiptLots.set(line.lotId, line.lotNumber + " · " + line.skuCode)
  }
  const { save, pending, feedback } = useSave()
  const filters = { status }

  return (
    <div className="stack">
      <div className="between">
        <Tabs
          value={status}
          onChange={setStatus}
          items={[
            { value: "", label: t("All", "Tất cả") },
            { value: "PENDING", label: t("Pending", "Chờ duyệt") },
            { value: "APPROVED", label: t("Approved", "Đã duyệt") },
            { value: "REJECTED", label: t("Rejected", "Từ chối") },
          ]}
        />
        {canWrite && (
          <Button onClick={() => setCreateOpen(true)}>
            <Plus />
            {t("Request return", "Yêu cầu trả hàng")}
          </Button>
        )}
      </div>

      <ReturnsTable
        key={JSON.stringify(filters)}
        filters={filters}
        actorId={actor.id}
        canApprove={canApprove}
        locale={locale}
        date={date}
      />

      {createOpen && (
        <Modal
          open
          onClose={() => !pending && setCreateOpen(false)}
          title={t("Request supplier return", "Tạo yêu cầu trả hàng nhà cung cấp")}
          description={t(
            "Return stock from a posted goods receipt lot. Requires independent approval.",
            "Trả hàng từ lô thuộc phiếu nhập đã ghi sổ. Cần phê duyệt độc lập.",
          )}
        >
          <form
            className="stack"
            onSubmit={async (event) => {
              event.preventDefault()
              const fd = new FormData(event.currentTarget)
              const receiptId = String(fd.get("receiptId") ?? "")
              const lotId = String(fd.get("lotId") ?? "")
              const receipt = (receiptsQuery.data ?? []).find((r) => r.id === receiptId)
              if (!receipt || !lotId) return
              const created = await save<InventoryReturn>({
                path: "inventory/returns",
                body: {
                  purchaseOrderId: receipt.purchaseOrderId,
                  receiptId: receipt.id,
                  warehouseId: receipt.warehouseId,
                  lotId,
                  returnBaseUnits: Number(fd.get("returnBaseUnits") ?? 0),
                  reason: String(fd.get("reason") ?? "").trim(),
                },
              })
              if (created) {
                setCreateOpen(false)
                notify(t("Return request submitted for approval.", "Đã gửi yêu cầu trả hàng chờ duyệt."))
              }
            }}
          >
            <label className="field">
              {t("Posted goods receipt", "Phiếu nhập đã ghi sổ")}
              <select name="receiptId" required value={receiptId} onChange={(e) => setSelectedReceipt(e.target.value)} disabled={pending || !(receiptsQuery.data ?? []).length}>
                {(receiptsQuery.data ?? []).map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.receiptNo} · {r.poNo} ({r.warehouseName})
                  </option>
                ))}
              </select>
            </label>
            <div className="fields">
              <label className="field">
                {t("Lot", "Lô hàng")}
                <select name="lotId" key={receiptId} required disabled={pending || receiptLots.size === 0}>
                  {[...receiptLots].map(([id, label]) => (
                    <option key={id} value={id}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
              <label className="field">
                {t("Return base units", "Số đơn vị trả")}
                <input type="number" name="returnBaseUnits" min={1} required disabled={pending} />
              </label>
            </div>
            <label className="field">
              {t("Reason", "Lý do")}
              <input name="reason" required maxLength={240} disabled={pending} />
            </label>
            {feedback}
            <div className="actions">
              <Button variant="outline" disabled={pending} onClick={() => setCreateOpen(false)}>
                {t("Cancel", "Hủy")}
              </Button>
              <Button
                type="submit"
                disabled={pending || receiptLots.size === 0}
              >
                {t("Submit return", "Gửi yêu cầu trả")}
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  )
}

function ReturnsTable({
  filters,
  actorId,
  canApprove,
  locale,
  date,
}: {
  filters: Record<string, string>
  actorId: string
  canApprove: boolean
  locale: "en" | "vi"
  date: (iso: string) => string
}) {
  const { t } = useApp()
  const query = useList<InventoryReturn>("inventory/returns", filters)

  return (
    <Results query={query}>
      <Grid
        name={t("Supplier returns", "Yêu cầu trả hàng NCC")}
        rows={query.rows}
        identify={(r) => r.id}
        columns={[
          [t("Return no", "Số phiếu trả"), (r) => <span className="fulfill-mono">{r.returnNo}</span>],
          [t("Return units", "Số đơn vị trả"), (r) => formatUnits(r.returnBaseUnits, locale), "number"],
          [t("Status", "Trạng thái"), (r) => <Status value={r.status} />],
          [t("Reason", "Lý do"), (r) => r.reason],
          [t("Created", "Ngày tạo"), (r) => date(r.createdAt)],
          [
            t("Governance", "Phê duyệt"),
            (r) => {
              if (r.status !== "PENDING" || !canApprove) return r.decisionReason || "—"
              if (r.requestedBy === actorId) {
                return (
                  <Badge tone="danger">
                    <ShieldAlert size={13} aria-hidden="true" /> {t("SoD: self-approval blocked", "SoD: chặn tự duyệt")}
                  </Badge>
                )
              }
              return (
                <div className="row">
                  <Confirm
                    label={t("Approve", "Duyệt")}
                    target={r.returnNo}
                    path={"inventory/returns/" + r.id + "/approve"}
                    version={r.version}
                    description={t("Approve and post this supplier return.", "Phê duyệt và ghi sổ trả hàng này.")}
                    reason
                  />
                  <Confirm
                    label={t("Reject", "Từ chối")}
                    target={r.returnNo}
                    path={"inventory/returns/" + r.id + "/reject"}
                    version={r.version}
                    description={t("Reject this supplier return.", "Từ chối yêu cầu trả hàng này.")}
                    danger
                    reason
                  />
                </div>
              )
            },
          ],
        ]}
        empty={<Empty title={t("No supplier returns yet", "Chưa có yêu cầu trả hàng")} />}
      />
      {query.pager}
    </Results>
  )
}
