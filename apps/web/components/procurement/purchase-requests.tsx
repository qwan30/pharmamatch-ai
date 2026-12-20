"use client"
import { useState } from "react"
import Link from "next/link"
import { ArrowUpRight, Plus } from "lucide-react"
import type { PurchaseRequest, PurchaseRequestDetail, SKU } from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { formatVnd } from "@/lib/design/money"
import { Button, Empty, Modal, PageHeader, Search, Status, Tabs } from "@/components/ui"
import { Results, useDirectory, useList, useResource, useSave } from "@/components/catalog/api"
import { Back, Confirm, Grid } from "@/components/catalog/shared"

import { Sourcing } from "./sourcing"

export function PurchaseRequestsInbox() {
  const { t, w, actor, date } = useApp()
  const [status, setStatus] = useState("")
  const [searchInput, setSearchInput] = useState("")
  const [q, setQ] = useState("")
  const [createOpen, setCreateOpen] = useState(false)

  const canCreate =
    actor.roles.some((r) => ["Admin", "Buyer"].includes(r)) ||
    !!w.permissions?.some((p) => p === "procurement.write" || p === "pr.write")
  const filters = { status, q }

  return (
    <>
      <PageHeader
        title={t("Purchase requests", "Yêu cầu mua hàng")}
        subtitle={t(
          "Compare eligible supplier offers, build split sourcing plans, and generate draft purchase orders.",
          "So sánh báo giá hợp lệ, lập kế hoạch chia nguồn và tạo đơn mua hàng nháp.",
        )}
      >
        {canCreate && (
          <Button onClick={() => setCreateOpen(true)}>
            <Plus />
            {t("New purchase request", "Tạo yêu cầu mua")}
          </Button>
        )}
      </PageHeader>

      <Tabs
        value={status}
        onChange={setStatus}
        items={[
          { value: "", label: t("All", "Tất cả") },
          { value: "OPEN", label: t("Open", "Đang mở") },
          {
            value: "PARTIALLY_ALLOCATED",
            label: t("Partially allocated", "Phân bổ một phần"),
          },
          { value: "ALLOCATED", label: t("Allocated", "Đã phân bổ") },
          { value: "CANCELLED", label: t("Cancelled", "Đã hủy") },
          { value: "CLOSED", label: t("Closed", "Đã đóng") },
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
          placeholder={t("Search PR number or title…", "Tìm mã yêu cầu hoặc tiêu đề…")}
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

      <RequestsTable key={JSON.stringify(filters)} filters={filters} date={date} />
      {createOpen && <CreateRequestModal onClose={() => setCreateOpen(false)} />}
    </>
  )
}

function RequestsTable({ filters, date }: { filters: Record<string, string>; date: (iso: string) => string }) {
  const { t } = useApp()
  const query = useList<PurchaseRequest>("purchase-requests", filters)
  return (
    <Results query={query}>
      <Grid
        name={t("Purchase requests", "Yêu cầu mua hàng")}
        rows={query.rows}
        identify={(pr) => pr.id}
        columns={[
          [
            t("Request", "Yêu cầu"),
            (pr) => (
              <div>
                <Link className="link" href={"/purchase-requests/" + pr.id}>
                  {pr.requestNo} · {pr.title}
                </Link>
                <div className="small muted">{pr.warehouseName}</div>
              </div>
            ),
          ],
          [t("Status", "Trạng thái"), (pr) => <Status value={pr.status} />],
          [
            t("Allocated / Requested", "Đã phân bổ / Yêu cầu"),
            (pr) => `${pr.totalAllocatedPacks} / ${pr.totalRequestedPacks} (${pr.lineCount} ${t("lines", "dòng")})`,
            "number",
          ],
          [t("Need by", "Ngày cần"), (pr) => pr.needByDate || "—"],
          [t("Updated", "Cập nhật"), (pr) => date(pr.updatedAt)],
          [
            t("Action", "Thao tác"),
            (pr) => (
              <Link className="link row" href={"/purchase-requests/" + pr.id}>
                {t("Open", "Mở")}
                <ArrowUpRight size={15} />
              </Link>
            ),
          ],
        ]}
        empty={<Empty title={t("No purchase requests yet", "Chưa có yêu cầu mua hàng nào")} />}
      />
      {query.pager}
    </Results>
  )
}

function CreateRequestModal({ onClose }: { onClose: () => void }) {
  const { t, w, go, notify } = useApp()
  const skus = useDirectory<SKU>("catalog/skus", {}, !!w.permissions?.includes("catalog.read"))
  const { save, pending, feedback } = useSave()
  const activeSkus = skus.data?.filter((s) => s.status === "ACTIVE") ?? []
  const activeWarehouses = w.warehouses.filter((wh) => wh.active)

  return (
    <Modal open onClose={() => !pending && onClose()} title={t("New purchase request", "Tạo yêu cầu mua")}>
      <form
        className="stack"
        onSubmit={async (event) => {
          event.preventDefault()
          const fd = new FormData(event.currentTarget)
          const needByDate = String(fd.get("needByDate") ?? "").trim()
          const created = await save<PurchaseRequest>({
            path: "purchase-requests",
            body: {
              warehouseId: String(fd.get("warehouseId")),
              title: String(fd.get("title") ?? "").trim(),
              needByDate: needByDate || null,
              lines: [
                {
                  skuId: String(fd.get("skuId")),
                  requestedPacks: Number(fd.get("requestedPacks")),
                },
              ],
            },
          })
          if (created) {
            onClose()
            notify(t("Purchase request created.", "Đã tạo yêu cầu mua."))
            go("/purchase-requests/" + created.id)
          }
        }}
      >
        <label className="field">
          {t("Title", "Tiêu đề")}
          <input name="title" required maxLength={160} disabled={pending} />
        </label>
        <div className="fields">
          <label className="field">
            {t("Warehouse", "Kho nhận hàng")}
            <select name="warehouseId" required disabled={pending}>
              {activeWarehouses.map((wh) => (
                <option key={wh.id} value={wh.id}>
                  {wh.name} ({wh.code})
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            {t("Need-by date", "Ngày cần hàng")}
            <input type="date" name="needByDate" disabled={pending} />
          </label>
        </div>
        <div className="fields">
          <label className="field">
            SKU
            <select name="skuId" required disabled={pending}>
              {activeSkus.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.skuCode} · {s.brand}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            {t("Requested packs", "Số hộp yêu cầu")}
            <input type="number" name="requestedPacks" min={1} defaultValue={10} required disabled={pending} />
          </label>
        </div>
        {feedback}
        <div className="actions">
          <Button variant="outline" disabled={pending} onClick={onClose}>
            {t("Cancel", "Hủy")}
          </Button>
          <Button type="submit" disabled={pending || !activeWarehouses.length || !activeSkus.length}>
            {t("Create request", "Tạo yêu cầu")}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export function PurchaseRequestDetailView({ id }: { id: string }) {
  const { t, w, actor, locale, date } = useApp()
  const query = useResource<PurchaseRequestDetail>("purchase-requests/" + id)
  const detail = query.data?.data
  const pr = detail?.purchaseRequest
  const canEdit =
    actor.roles.some((r) => ["Admin", "Buyer"].includes(r)) ||
    !!w.permissions?.some((p) => p === "procurement.write" || p === "pr.write")
  const canSource = canEdit && !!pr && ["DRAFT", "OPEN", "PARTIALLY_ALLOCATED"].includes(pr.status)

  return (
    <>
      <Back href="/purchase-requests">{t("Purchase requests", "Yêu cầu mua hàng")}</Back>
      <Results query={query}>
        {detail && pr && (
          <>
            <PageHeader
              title={pr.requestNo + " · " + pr.title}
              subtitle={
                <span>
                  {pr.warehouseName} · v{pr.version} <Status value={pr.status} />
                </span>
              }
            >
              {canSource && (
                <Confirm
                  label={t("Cancel request", "Hủy yêu cầu")}
                  target={pr.requestNo}
                  path={"purchase-requests/" + pr.id + "/cancel"}
                  version={pr.version}
                  description={t("Cancel remaining unallocated demand.", "Hủy phần nhu cầu chưa phân bổ.")}
                  danger
                  reason
                />
              )}
            </PageHeader>

            <section className="panel stack">
              <h2>{t("Requested lines", "Danh sách mặt hàng yêu cầu")}</h2>
              <Grid
                name={t("Purchase request lines", "Dòng yêu cầu mua")}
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
                  [t("Pack", "Quy cách"), (line) => `${line.orderUnit} (${line.baseUnitsPerOrderPack})`],
                  [t("Requested", "Yêu cầu"), (line) => line.requestedPacks, "number"],
                  [t("Allocated", "Đã phân bổ"), (line) => line.allocatedPacks, "number"],
                  [t("Remaining", "Còn lại"), (line) => line.remainingPacks, "number"],
                ]}
              />
            </section>

            {canSource && <Sourcing key={pr.id + ":" + pr.version} request={pr} refresh={query.refetch} />}

            <section className="panel stack">
              <h2>{t("Generated purchase orders", "Đơn mua hàng đã tạo")}</h2>
              {detail.sourcingPlans.map(
                (plan) =>
                  plan.budgetVnd && (
                    <div key={plan.id} className="row small">
                      <Status value={plan.status} />
                      {date(plan.createdAt)}
                      <strong>{formatVnd(plan.totalVnd, locale)}</strong>
                      {t("of decision limit", "trên hạn mức đã chọn")} {formatVnd(plan.budgetVnd, locale)}
                    </div>
                  ),
              )}
              <Grid
                name={t("Linked purchase orders", "Đơn mua hàng liên kết")}
                rows={detail.purchaseOrders}
                identify={(po) => po.id}
                columns={[
                  [
                    "PO",
                    (po) => (
                      <Link className="link" href={"/purchase-orders/" + po.id}>
                        {po.poNo}
                      </Link>
                    ),
                  ],
                  [t("Supplier", "Nhà cung cấp"), (po) => po.supplierName],
                  [t("Status", "Trạng thái"), (po) => <Status value={po.status} />],
                  [t("Total (VND)", "Tổng cộng (VND)"), (po) => formatVnd(po.totalVnd, locale), "number"],
                  [t("Updated", "Cập nhật"), (po) => date(po.updatedAt)],
                ]}
                empty={<Empty title={t("No purchase orders created yet", "Chưa có đơn mua hàng nào được tạo")} />}
              />
            </section>
          </>
        )}
      </Results>
    </>
  )
}
