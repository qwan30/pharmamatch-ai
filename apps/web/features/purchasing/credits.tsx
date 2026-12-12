import { useState } from "react"
import { Button, Modal } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { Invoice } from "@/lib/model"
import { creditOptions, credits, netInvoiceTotal } from "./calculations"
import { nameOf } from "./common"

export function CreditNotes({ invoice, units }: { invoice: Invoice; units: number }) {
  const { w, t, can, date, act, money, pending, notify } = useApp()
  const [open, show] = useState(false)
  const [stock, setStock] = useState("")
  const [amount, setAmount] = useState<number>()
  const options = creditOptions(w, invoice)
  const selected = options.find((o) => o.stock === stock) ?? options[0]
  const qty = amount ?? selected?.limit ?? 0
  const net = netInvoiceTotal(invoice, units)
  const after =
    Number.isSafeInteger(qty) && qty > 0 && qty <= selected?.limit
      ? netInvoiceTotal(invoice, units, qty)
      : undefined
  if (!selected && !invoice.credits?.length) return null
  const close = () => {
    show(false)
    setStock("")
    setAmount(undefined)
  }
  return (
    <section className="stack" aria-label={t("Linked credits", "Điều chỉnh liên kết")}>
      {invoice.credits?.map((c) => (
        <details key={c.reference}>
          <summary>
            {c.reference} · −{c.units} {t("units", "đơn vị")}
          </summary>
          <p>
            {c.stock} · {nameOf(w.members, c.actor)} · {date(c.time)}
          </p>
          <p className="muted">{c.reason}</p>
        </details>
      ))}
      {credits(invoice) > 0 && net !== undefined && (
        <div className="between">
          {t("Net after credits", "Sau điều chỉnh")}
          <strong>{money(net)}</strong>
        </div>
      )}
      {selected && (
        <>
          <div className="notice warning">
            {t(
              "Returned items require a supplier credit or correction.",
              "Hàng trả cần chứng từ điều chỉnh của nhà cung cấp.",
            )}
          </div>
          {can("Finance") && (
            <Button variant="outline" onClick={() => show(true)}>
              {t("Link credit", "Liên kết điều chỉnh")}
            </Button>
          )}
          <Modal
            open={open}
            title={t("Link supplier credit", "Liên kết chứng từ điều chỉnh")}
            description={[invoice.number, invoice.order, invoice.sku].join(" · ")}
            onClose={() => {
              if (!pending) close()
            }}
          >
            <form
              className="stack"
              onSubmit={async (e) => {
                e.preventDefault()
                const form = new FormData(e.currentTarget)
                if (
                  await act("purchasing.invoice.credit", {
                    id: invoice.id,
                    stock: selected.stock,
                    units: qty,
                    reference: form.get("reference"),
                    reason: form.get("reason"),
                  })
                ) {
                  close()
                  notify(t("Credit linked", "Đã liên kết điều chỉnh"))
                }
              }}
            >
              <label className="field">
                {t("Approved return", "Trả hàng đã duyệt")}
                <select
                  required
                  value={selected.stock}
                  onChange={(e) => {
                    setStock(e.target.value)
                    setAmount(undefined)
                  }}
                >
                  {options.map((o) => (
                    <option key={o.stock} value={o.stock}>
                      {o.stock} · {o.receipt} · {o.limit} {t("units", "đơn vị")}
                    </option>
                  ))}
                </select>
              </label>
              <div className="fields">
                <label className="field">
                  {t("Credit reference", "Mã điều chỉnh")}
                  <input name="reference" required maxLength={160} />
                </label>
                <label className="field">
                  {t("Base units", "Đơn vị cơ sở")}
                  <input
                    type="number"
                    min={1}
                    step={1}
                    max={selected.limit}
                    value={qty || ""}
                    required
                    onChange={(e) => setAmount(Number(e.target.value))}
                  />
                </label>
              </div>
              <label className="field">
                {t("Reason and evidence", "Lý do và bằng chứng")}
                <textarea name="reason" required maxLength={1000} />
              </label>
              {after !== undefined && net !== undefined && (
                <div className="notice">
                  <p>
                    {t("Credit including tax", "Điều chỉnh gồm thuế")} · {money(net - after)}
                  </p>
                  <p>
                    {t("Net after credits", "Sau điều chỉnh")} · {money(after)}
                  </p>
                  <p>
                    {t(
                      "Proportional to returned units, rounded to whole VND. The original invoice stays on file.",
                      "Tính theo tỷ lệ số lượng trả, làm tròn đến đồng. Hóa đơn gốc được giữ nguyên.",
                    )}
                  </p>
                </div>
              )}
              <div className="actions">
                <Button variant="outline" disabled={pending} onClick={close}>
                  {t("Cancel", "Hủy")}
                </Button>
                <Button type="submit" disabled={pending || after === undefined}>
                  {t("Confirm credit", "Xác nhận điều chỉnh")}
                </Button>
              </div>
            </form>
          </Modal>
        </>
      )}
    </section>
  )
}
