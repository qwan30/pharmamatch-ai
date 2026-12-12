import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { useState } from "react"
import { Plus, Trash2 } from "lucide-react"
import { Button, Modal } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { Order } from "@/lib/model"
import { eligible, estimate, productAt } from "./calculations"
import { Issue, MoneySummary, nameOf, useLeavePrompt, WarehouseField } from "./common"

export function OrderEditor({ order, onClose }: { order?: Order; onClose?: () => void }) {
  const { w, t, act, go, date, money, pending } = useApp()
  const query = useSearchParams()
  const first = w.offers.find((o) => o.id === query.get("offer"))
  const [supplier, setSupplier] = useState(
    order?.supplier ?? first?.supplier ?? w.suppliers.find((s) => s.active)?.id ?? "",
  )
  const [warehouse, setWarehouse] = useState(order?.warehouse ?? w.warehouses.find((h) => h.active)?.id ?? "")
  const [rows, setRows] = useState(
    order?.lines.map((l) => ({ offer: l.offer, qty: l.qty })) ?? [
      { offer: first?.id ?? "", qty: Number(query.get("qty")) || first?.moq || 1 },
    ],
  )
  const [dirty, setDirty] = useState(false)
  const [preview, setPreview] = useState<Order>()
  const [version] = useState(w.version)
  const [title, setTitle] = useState(order?.title ?? "")
  const [note, setNote] = useState(order?.note ?? "")
  const [priority, setPriority] = useState(order?.priority ?? false)
  useLeavePrompt(dirty)
  const offers = w.offers.filter((o) => o.supplier === supplier)
  const selected = rows.map((l) => offers.find((o) => o.id === l.offer))
  const lines = rows.map((row, i) => ({ ...row, offerVersion: selected[i]?.version }))
  const data = { id: order?.id, title, warehouse, lines, note, priority }
  const stale = w.version !== version
  const linked = Boolean(order?.request)
  const duplicate = new Set(selected.map((o) => o?.sku)).size !== rows.length
  const allowed = !stale && !duplicate && selected.every((o, i) => o && eligible(w, o, rows[i].qty))
  const amounts = estimate(rows.map((l, i) => ({ ...l, price: selected[i]?.price ?? 0 })))
  const save = async () => {
    const result = await act("purchasing.order.save", data)
    if (result) {
      setDirty(false)
      setPreview(undefined)
      onClose?.()
      if (result.href) go(result.href)
    }
  }
  return (
    <>
      <form
        className="buy-layout"
        onChange={() => setDirty(true)}
        onSubmit={async (e) => {
          e.preventDefault()
          const result = await act("purchasing.order.preview", data)
          if (result?.preview) setPreview(result.preview)
        }}
      >
        <div className="stack">
          <section className="panel stack">
            <label className="field">
              {t("Order title", "Tên đơn hàng")}
              <input required maxLength={160} value={title} onChange={(e) => setTitle(e.target.value)} />
            </label>
            <div className="fields">
              <label className="field">
                {t("Supplier", "Nhà cung cấp")}
                <select
                  value={supplier}
                  required
                  onChange={(e) => {
                    const next = e.target.value
                    setSupplier(next)
                    setRows(
                      linked && order
                        ? order.lines.map((l) => ({
                            qty: l.qty,
                            offer: w.offers.find((o) => o.sku === l.sku && o.supplier === next)?.id ?? "",
                          }))
                        : [{ offer: "", qty: 1 }],
                    )
                  }}
                >
                  <option value="">{t("Choose supplier", "Chọn nhà cung cấp")}</option>
                  {w.suppliers
                    .filter((s) => s.active)
                    .map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                </select>
              </label>
              <WarehouseField disabled={linked} value={warehouse} onChange={setWarehouse} />
            </div>
            <label className="field">
              {t("Note (optional)", "Ghi chú (tùy chọn)")}
              <textarea rows={2} value={note} maxLength={1000} onChange={(e) => setNote(e.target.value)} />
            </label>
            <label className="row">
              <input type="checkbox" checked={priority} onChange={(e) => setPriority(e.target.checked)} />
              {t("Priority order", "Đơn ưu tiên")}
            </label>
          </section>
          <section className="panel stack">
            <div className="between">
              <h2>{t("Order lines", "Chi tiết đơn")}</h2>
              {!linked && (
                <Button
                  variant="outline"
                  disabled={rows.length >= 100}
                  onClick={() => {
                    setDirty(true)
                    setRows([...rows, { offer: "", qty: 1 }])
                  }}
                >
                  <Plus />
                  {t("Add line", "Thêm dòng")}
                </Button>
              )}
            </div>
            {linked && (
              <p className="notice">
                {t(
                  "Quantities follow the linked request. Cancel this draft to reallocate.",
                  "Số lượng theo đề nghị đã liên kết. Hủy bản nháp để phân bổ lại.",
                )}
              </p>
            )}
            {rows.map((l, i) => {
              const o = selected[i]
              return (
                <div key={i} className="buy-offer">
                  <div className="buy-line">
                    <label className="field">
                      {t("SKU and offer", "SKU và báo giá")}
                      <select
                        value={l.offer}
                        required
                        onChange={(e) =>
                          setRows(rows.map((row, j) => (j === i ? { ...row, offer: e.target.value } : row)))
                        }
                      >
                        <option value="">{t("Choose an offer", "Chọn báo giá")}</option>
                        {offers
                          .filter((item) => !linked || item.sku === order?.lines[i].sku)
                          .map((item) => (
                            <option key={item.id} value={item.id}>
                              {[
                                productAt(w, item.sku, item.skuVersion)?.name ?? item.sku,
                                item.sku,
                                item.id + " v" + item.version,
                                money(item.price),
                              ].join(" · ")}
                            </option>
                          ))}
                      </select>
                    </label>
                    <label className="field">
                      {t("Packs", "Số gói")}
                      <input
                        type="number"
                        min={1}
                        max={1000000}
                        required
                        disabled={linked}
                        value={l.qty || ""}
                        onChange={(e) =>
                          setRows(
                            rows.map((row, j) => (j === i ? { ...row, qty: Number(e.target.value) } : row)),
                          )
                        }
                      />
                    </label>
                    {!linked && (
                      <Button
                        variant="ghost"
                        size="icon"
                        aria-label={t("Remove line", "Xóa dòng") + " " + (i + 1)}
                        disabled={rows.length === 1}
                        onClick={() => {
                          setDirty(true)
                          setRows(rows.filter((_, j) => i !== j))
                        }}
                      >
                        <Trash2 />
                      </Button>
                    )}
                  </div>
                  {o && (
                    <>
                      <div className="small muted">
                        {productAt(w, o.sku, o.skuVersion)?.pack} · {t("Min.", "Tối thiểu")} {o.moq} ·{" "}
                        {t("Available", "Khả dụng")} {o.available} · {t("Valid through", "Hiệu lực đến")}{" "}
                        {date(o.until)}
                      </div>
                      <div className="between">
                        <Link
                          className="link small"
                          href={
                            o.source && w.documents.some((d) => d.id === o.source)
                              ? "/documents/" + o.source
                              : "/offers"
                          }
                        >
                          {o.source ?? o.id}
                        </Link>
                        <strong>
                          {money(o.price)} × {l.qty} = {money(o.price * l.qty)}
                        </strong>
                      </div>
                      {!eligible(w, o, l.qty) && <Issue code="OFFER_INVALID" />}
                    </>
                  )}
                </div>
              )
            })}
            {duplicate && <Issue code="DUPLICATE_SKU" />}
          </section>
        </div>
        <aside className="panel stack">
          <h2>{t("Order summary", "Tổng quan đơn")}</h2>
          {stale && <Issue code="STALE_TERMS" />}
          {amounts ? <MoneySummary amounts={amounts} /> : <Issue code="AMOUNT_INVALID" />}
          <Button type="submit" disabled={pending || !allowed || !amounts}>
            {t("Review draft", "Kiểm tra bản nháp")}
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
      </form>
      <Modal
        open={!!preview}
        onClose={() => {
          if (!pending) setPreview(undefined)
        }}
        title={t("Review draft", "Kiểm tra bản nháp")}
      >
        {preview && (
          <div className="stack">
            <strong>{preview.title}</strong>
            <div>
              {nameOf(w.suppliers, preview.supplier)} · {nameOf(w.warehouses, preview.warehouse)}
            </div>
            {preview.lines.map((l) => (
              <div key={l.sku} className="between">
                <span>
                  {l.sku} · {l.offer} v{l.offerVersion}
                </span>
                <strong>
                  {l.qty} × {money(l.price)}
                </strong>
              </div>
            ))}
            <MoneySummary amounts={preview} />
            <Button disabled={pending || !allowed} onClick={save}>
              {t("Save draft", "Lưu nháp")}
            </Button>
          </div>
        )}
      </Modal>
    </>
  )
}
