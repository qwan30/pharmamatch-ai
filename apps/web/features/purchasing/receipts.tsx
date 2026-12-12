import { useState } from "react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { Plus } from "lucide-react"
import { Badge, Button, Empty, PageHeader, Status } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { Receipt } from "@/lib/model"
import { packUnits, pendingStock, received, remaining, returned, today, productAt } from "./calculations"
import { Back, Confirm, Grid, Issue, Missing, nameOf, Sku, useLeavePrompt } from "./common"

function ReceiptEditor({ r, onClose }: { r?: Receipt; onClose?: () => void }) {
  const { w, t, act, go, pending } = useApp()
  const query = useSearchParams()
  const orders = w.orders.filter((o) => ["DISPATCHED", "PARTIALLY_RECEIVED"].includes(o.status))
  const [order, setOrder] = useState(r?.order ?? query.get("order") ?? orders[0]?.id ?? "")
  const o = orders.find((item) => item.id === order)
  const [sku, setSku] = useState(r?.sku ?? "")
  const line = o?.lines.find((l) => l.sku === sku) ?? o?.lines.find((l) => remaining(w, o, l) > 0)
  const [qty, setQty] = useState<number | undefined>(r?.qty)
  const [expiry, setExpiry] = useState(r?.expiry ?? "")
  const [condition, setCondition] = useState(r?.rejected ? "REJECTED" : (r?.condition ?? ""))
  const [dirty, setDirty] = useState(false)
  useLeavePrompt(dirty)
  if (!orders.length)
    return (
      <Empty title={t("No orders awaiting receipt", "Không có đơn đang chờ nhập kho")}>
        <Link className="link" href="/purchase-orders">
          {t("View orders", "Xem đơn hàng")}
        </Link>
      </Empty>
    )
  const left = o && line ? remaining(w, o, line) : 0
  const units = line && packUnits(w, line)
  const count = qty ?? left
  const rejected = condition === "REJECTED"
  const expired = Boolean(expiry && expiry <= today() && condition === "AVAILABLE")
  return (
    <form
      className="buy-layout"
      onChange={() => setDirty(true)}
      onSubmit={async (e) => {
        e.preventDefault()
        const data = new FormData(e.currentTarget)
        const result = await act("purchasing.receipt.save", {
          id: r?.id,
          order,
          sku: line?.sku,
          qty: count,
          expiry,
          condition: rejected ? "QUARANTINED" : condition,
          rejected,
          lot: data.get("lot"),
          note: data.get("note"),
        })
        if (result) {
          setDirty(false)
          onClose?.()
          if (result.href) go(result.href)
        }
      }}
    >
      <section className="panel stack">
        <label className="field">
          {t("Purchase order", "Đơn mua hàng")}
          <select
            required
            disabled={!!r}
            value={order}
            onChange={(e) => {
              setOrder(e.target.value)
              setSku("")
              setQty(undefined)
            }}
          >
            <option value="">{t("Choose an order", "Chọn đơn")}</option>
            {orders.map((item) => (
              <option key={item.id} value={item.id}>
                {item.id} · {nameOf(w.suppliers, item.supplier)} · {item.title}
              </option>
            ))}
          </select>
        </label>
        {o && (
          <>
            <label className="field">
              {t("Order line", "Dòng đặt hàng")}
              <select
                required
                value={line?.sku ?? ""}
                onChange={(e) => {
                  setSku(e.target.value)
                  setQty(undefined)
                }}
              >
                {o.lines
                  .filter((l) => remaining(w, o, l) > 0)
                  .map((l) => (
                    <option key={l.sku} value={l.sku}>
                      {l.sku} · {productAt(w, l.sku, l.skuVersion)?.name}
                    </option>
                  ))}
              </select>
            </label>
            <div className="fields">
              <label className="field">
                {t("Packs delivered", "Số gói giao")}
                <input
                  required
                  type="number"
                  min={1}
                  max={left}
                  value={count || ""}
                  onChange={(e) => setQty(Number(e.target.value))}
                />
              </label>
              <label className="field">
                {t("Lot number", "Số lô")}
                <input required maxLength={160} name="lot" defaultValue={r?.lot} />
              </label>
              <label className="field">
                {t("Expiry date", "Hạn dùng")}
                <input type="date" value={expiry} required onChange={(e) => setExpiry(e.target.value)} />
              </label>
              <label className="field">
                {t("Inspection", "Kiểm tra")}
                <select value={condition} required onChange={(e) => setCondition(e.target.value)}>
                  <option value="">{t("Select outcome", "Chọn kết quả")}</option>
                  <option value="AVAILABLE">{t("Accepted", "Chấp nhận")}</option>
                  <option value="QUARANTINED">{t("Quarantine", "Cách ly")}</option>
                  <option value="REJECTED">{t("Rejected at dock", "Từ chối tại kho")}</option>
                </select>
              </label>
            </div>
            <label className="field">
              {rejected
                ? t("Rejection reason", "Lý do từ chối")
                : t("Inspection note (optional)", "Ghi chú kiểm tra (tùy chọn)")}
              <textarea required={rejected} name="note" maxLength={1000} defaultValue={r?.note} />
            </label>
          </>
        )}
      </section>
      {o && line && (
        <aside className="panel stack">
          <h3>{nameOf(w.warehouses, o.warehouse)}</h3>
          <Sku id={line.sku} version={line.skuVersion} />
          <dl className="buy-summary">
            <div>
              <dt>{t("Ordered", "Đã đặt")}</dt>
              <dd>{line.qty}</dd>
            </div>
            <div>
              <dt>{t("Received", "Đã nhận")}</dt>
              <dd>{received(w, o, line.sku)}</dd>
            </div>
            <div>
              <dt>{t("Remaining packs", "Số gói còn lại")}</dt>
              <dd>{left}</dd>
            </div>
            {units && (
              <div>
                <dt>{t("Projected units", "Số đơn vị dự kiến")}</dt>
                <dd>+{rejected ? 0 : count * units}</dd>
              </div>
            )}
          </dl>
          {expired && <Issue code="EXPIRED" />}
          {!units && <Issue code="PACK_MISMATCH" />}
          {count > left && <Issue code="OVER_RECEIPT" />}
          <Button type="submit" disabled={!units || pending || expired || count > left}>
            {t("Save receipt draft", "Lưu nháp phiếu nhập")}
          </Button>
          {onClose && (
            <Button
              variant="outline"
              onClick={() => {
                if (!dirty || window.confirm(t("Discard unsaved changes?", "Bỏ thay đổi chưa lưu?")))
                  onClose()
              }}
            >
              {t("Cancel", "Hủy")}
            </Button>
          )}
        </aside>
      )}
    </form>
  )
}

function ReceiptDetails({ r }: { r: Receipt }) {
  const { w, t, can, date, actor } = useApp()
  const [editing, setEditing] = useState(false)
  const o = w.orders.find((item) => item.id === r.order)
  const line = o?.lines.find((l) => l.sku === r.sku)
  if (!o || !line) return <Missing />
  const units = packUnits(w, line)
  const left = remaining(w, o, line)
  const returnedUnits = returned(w, r)
  const held = (units ?? 0) * r.qty - returnedUnits
  const draft = r.status === "DRAFT"
  const blocked = draft && (r.qty > left || !["DISPATCHED", "PARTIALLY_RECEIVED"].includes(o.status))
  const summary = (
    <div className="stack">
      <strong>
        {r.id} · {o.id} · {nameOf(w.warehouses, r.warehouse)}
      </strong>
      <Sku id={r.sku} version={line.skuVersion} />
      <div className="between">
        <span>
          {t("Lot", "Lô")} {r.lot} · {date(r.expiry)}
        </span>
        <Status value={r.rejected ? "REJECTED" : r.condition} />
      </div>
      <p>
        {r.qty} {t("packs", "gói")} · {r.rejected ? 0 : units ? r.qty * units : "—"}{" "}
        {t("base units", "đơn vị cơ sở")}
      </p>
      {returnedUnits > 0 && (
        <p className="notice warning">
          {t("Returned units", "Đã trả")} · {returnedUnits} · {t("Remaining units", "Còn lại")} · {held}
        </p>
      )}
      {r.note && <p>{r.note}</p>}
    </div>
  )
  if (editing) return <ReceiptEditor r={r} onClose={() => setEditing(false)} />
  return (
    <>
      <PageHeader title={r.id} subtitle={date(r.created)}>
        <Status value={r.status} />
        {draft && can("Warehouse") && (
          <>
            <Confirm
              reason
              danger
              operation="receipt.cancel"
              data={{ id: r.id }}
              label={t("Cancel draft", "Hủy bản nháp")}
            >
              {summary}
            </Confirm>
            {!blocked && (
              <Button variant="outline" onClick={() => setEditing(true)}>
                {t("Edit draft", "Sửa bản nháp")}
              </Button>
            )}
            <Confirm
              operation="receipt.post"
              data={{ id: r.id }}
              label={t("Post receipt", "Ghi sổ phiếu nhập")}
              disabled={
                blocked || !units || (!r.rejected && r.condition === "AVAILABLE" && r.expiry <= today())
              }
            >
              {summary}
              <p className="notice">
                {r.rejected
                  ? t(
                      "Records a rejected delivery. Stock and fulfillment stay unchanged.",
                      "Ghi nhận từ chối giao hàng. Tồn kho và lượng đã nhận giữ nguyên.",
                    )
                  : t(
                      "Posting adds a permanent movement to the inventory ledger.",
                      "Ghi sổ sẽ thêm một giao dịch không thể xóa vào sổ kho.",
                    )}
              </p>
            </Confirm>
          </>
        )}
        {can("Warehouse") && r.status === "POSTED" && !r.rejected && r.condition === "QUARANTINED" && (
          <Confirm
            reason
            operation="receipt.release"
            data={{ id: r.id }}
            label={t("Release quarantine", "Gỡ cách ly")}
            disabled={r.inspector === actor.id || r.expiry <= today() || pendingStock(w, r) || held <= 0}
          >
            {summary}
            <p>
              {t(
                "Confirm reinspection and transfer the remaining units to available stock.",
                "Xác nhận kiểm tra lại và chuyển số lượng còn lại sang hàng khả dụng.",
              )}
            </p>
          </Confirm>
        )}
      </PageHeader>
      {blocked && <Issue code={r.qty > left ? "OVER_RECEIPT" : "BAD_STATE"} />}
      <section className="panel stack">
        {summary}
        {r.inspector && (
          <span className="muted small">
            {t("Inspected by", "Kiểm tra bởi")} {nameOf(w.members, r.inspector)}
          </span>
        )}
        {r.status === "POSTED" && !r.rejected && r.condition === "QUARANTINED" && held > 0 && (
          <p className="notice warning">
            {t(
              "Independent inspection is required before release. Expired stock cannot be released.",
              "Cần kiểm tra độc lập để gỡ cách ly. Hàng hết hạn không thể chuyển sang khả dụng.",
            )}
          </p>
        )}
        {r.releasedBy && (
          <span>
            {t("Released by", "Gỡ cách ly bởi")} {nameOf(w.members, r.releasedBy)}
          </span>
        )}
        <div className="between">
          <Link className="link" href={"/purchase-orders/" + o.id}>
            {o.id} · {o.title}
          </Link>
          <span>
            {left} {t("packs remaining", "gói còn lại")}
          </span>
        </div>
        {r.lotId && (
          <Link className="link" href={"/inventory/movements?lot=" + r.lotId}>
            {t("View stock movements", "Xem biến động kho")}
          </Link>
        )}
      </section>
    </>
  )
}

export function Receipts({ id }: { id?: string }) {
  const { w, t, date, can } = useApp()
  const title = t("Goods receipts", "Phiếu nhập kho")
  const create = t("New receipt", "Tạo phiếu nhập")
  const r = w.receipts.find((row) => row.id === id)
  if (id)
    return (
      <>
        <Back href="/receipts">{title}</Back>
        {id === "new" && can("Warehouse") ? (
          <>
            <PageHeader title={create} />
            <ReceiptEditor />
          </>
        ) : r ? (
          <ReceiptDetails r={r} />
        ) : (
          <Missing />
        )}
      </>
    )
  return (
    <>
      <PageHeader title={title}>
        {can("Warehouse") && (
          <Button asChild>
            <Link href="/receipts/new">
              <Plus />
              {create}
            </Link>
          </Button>
        )}
      </PageHeader>
      <Grid
        rows={w.receipts}
        search={(r) => [r.id, r.lot, r.order, r.sku, productAt(w, r.sku, r.skuVersion)?.name].join(" ")}
        placeholder={t("Search receipt, order or lot", "Tìm phiếu, đơn hoặc lô")}
        heads={[
          t("Receipt", "Phiếu nhập"),
          t("Order", "Đơn hàng"),
          "SKU",
          t("Lot", "Lô"),
          t("Packs", "Số gói"),
          t("Inspection", "Kiểm tra"),
          t("Status", "Trạng thái"),
        ]}
        render={(r) => (
          <>
            <td>
              <Link className="link" href={"/receipts/" + r.id}>
                {r.id}
              </Link>
              <div className="muted small">{date(r.created)}</div>
            </td>
            <td>{r.order}</td>
            <td>
              <Sku id={r.sku} version={r.skuVersion} />
            </td>
            <td>{r.lot}</td>
            <td>{r.qty}</td>
            <td>
              {r.rejected ? (
                <Badge tone="danger">{t("Rejected at dock", "Từ chối tại kho")}</Badge>
              ) : (
                <Status value={r.condition} />
              )}
            </td>
            <td>
              <Status value={r.status} />
            </td>
          </>
        )}
      />
    </>
  )
}
