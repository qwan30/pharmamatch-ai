import { useState } from "react"
import { useSearchParams } from "next/navigation"
import Link from "next/link"
import { FileText, Plus } from "lucide-react"
import { Button, Empty, PageHeader, Status } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { Invoice } from "@/lib/model"
import { CreditNotes } from "./credits"
import {
  accepted,
  acceptedUnits,
  creditOptions,
  billedUnits,
  credits,
  estimate,
  issueFor,
  posted,
  packUnits,
  productAt,
  returned,
} from "./calculations"
import { Back, Confirm, Grid, Issue, Missing, MoneySummary, nameOf, Sku, useLeavePrompt } from "./common"

function InvoiceEditor({ invoice, onClose }: { invoice?: Invoice; onClose?: () => void }) {
  const { w, t, act, pending, go, money } = useApp()
  const query = useSearchParams()
  const orders = w.orders.filter((o) => ["DISPATCHED", "PARTIALLY_RECEIVED", "RECEIVED"].includes(o.status))
  const [order, setOrder] = useState(invoice?.order ?? query.get("order") ?? orders[0]?.id ?? "")
  const [sku, setSku] = useState(invoice?.sku ?? "")
  const [qty, setQty] = useState(invoice?.qty ?? 0)
  const [price, setPrice] = useState(invoice?.price ?? 0)
  const [dirty, setDirty] = useState(false)
  useLeavePrompt(dirty)
  const o = orders.find((o) => o.id === order)
  const line = o?.lines.find((l) => l.sku === sku)
  const amounts = estimate([{ qty, price }])
  if (!orders.length) return <Empty title={t("No dispatched orders available", "Chưa có đơn đã gửi")} />
  return (
    <form
      className="buy-layout"
      onChange={() => setDirty(true)}
      onSubmit={async (e) => {
        e.preventDefault()
        const data = new FormData(e.currentTarget)
        const result = await act(invoice ? "purchasing.invoice.correct" : "purchasing.invoice.create", {
          id: invoice?.id,
          number: data.get("number"),
          reason: data.get("reason"),
          order,
          sku,
          qty,
          price,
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
          {t("Invoice number", "Số hóa đơn")}
          <input name="number" maxLength={160} required defaultValue={invoice?.number} />
        </label>
        <label className="field">
          {t("Linked purchase order", "Đơn mua hàng liên kết")}
          <select value={order} required onChange={(e) => setOrder(e.target.value)}>
            <option value="">{t("Choose an order", "Chọn đơn")}</option>
            {orders.map((item) => (
              <option key={item.id} value={item.id}>
                {item.id} · {nameOf(w.suppliers, item.supplier)} · {item.title}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          {t("Invoiced SKU", "SKU trên hóa đơn")}
          <select value={sku} required onChange={(e) => setSku(e.target.value)}>
            <option value="">{t("Choose an exact SKU", "Chọn đúng SKU")}</option>
            {w.products
              .map((p) => productAt(w, p.id, o?.lines.find((l) => l.sku === p.id)?.skuVersion))
              .map(
                (p) =>
                  p && (
                    <option key={p.id} value={p.id}>
                      {[p.name, p.id, p.pack, p.manufacturer].join(" · ")}
                    </option>
                  ),
              )}
          </select>
        </label>
        <div className="fields">
          <label className="field">
            {t("Billed packs", "Số gói tính tiền")}
            <input
              type="number"
              min={1}
              required
              value={qty || ""}
              onChange={(e) => setQty(Number(e.target.value))}
            />
          </label>
          <label className="field">
            {t("Net price per pack (VND)", "Đơn giá trước thuế (VND)")}
            <input
              type="number"
              min={1}
              required
              value={price || ""}
              onChange={(e) => setPrice(Number(e.target.value))}
            />
          </label>
        </div>
        {invoice && (
          <label className="field">
            {t("Reason and supporting evidence", "Lý do và bằng chứng điều chỉnh")}
            <textarea required name="reason" maxLength={1000} />
          </label>
        )}
      </section>
      <aside className="panel stack">
        <h3>{t("Invoice amount", "Giá trị hóa đơn")}</h3>
        {amounts ? <MoneySummary amounts={amounts} /> : <Issue code="AMOUNT_INVALID" />}
        {o && line && (
          <p className="notice">
            {t("Ordered", "Đã đặt")} {line.qty} × {money(line.price)} · {t("Accepted", "Đã nhận hợp lệ")}{" "}
            {accepted(w, o, line)}
          </p>
        )}
        {o && sku && !line && <Issue code="SKU_MISMATCH" />}
        <Button type="submit" disabled={pending || !amounts}>
          {invoice ? t("Save correction", "Lưu điều chỉnh") : t("Save draft", "Lưu nháp")}
        </Button>
        {onClose && (
          <Button
            variant="outline"
            onClick={() => {
              if (!dirty || window.confirm(t("Discard unsaved changes?", "Bỏ thay đổi chưa lưu?"))) onClose()
            }}
          >
            {t("Cancel", "Hủy")}
          </Button>
        )}
      </aside>
    </form>
  )
}

function InvoiceDetails({ invoice: i }: { invoice: Invoice }) {
  const { w, t, money, can, date, act, pending } = useApp()
  const [editing, setEditing] = useState(false)
  const order = w.orders.find((o) => o.id === i.order)
  const line = order?.lines.find((l) => l.sku === i.sku)
  const finance = can("Finance")
  const resolved = ["ACCEPTED", "REJECTED"].includes(i.status)
  const issue = !resolved ? issueFor(w, i) : i.issue
  const receipts = order ? posted(w, order, i.sku) : []
  const allowed = order && line ? accepted(w, order, line) : undefined
  const units = line && packUnits(w, line)
  const allocated = order && line ? billedUnits(w, order, line) : 0
  const net = units ? i.qty * units - credits(i) : undefined
  const expected = line && estimate([{ qty: i.qty, price: line.price }])
  const paid = estimate([i])
  const used = allocated - (i.status === "ACCEPTED" ? (net ?? 0) : 0)
  const variance = expected ? i.total - expected.total : undefined
  const summary = (
    <div className="stack">
      <strong>
        {i.number} · {i.order} · {order && nameOf(w.suppliers, order.supplier)}
      </strong>
      <Sku id={i.sku} version={line?.skuVersion} />
      <div className="between">
        <span>
          {i.qty} × {money(i.price)}
        </span>
        <strong>{money(i.total)}</strong>
      </div>
    </div>
  )
  if (editing) return <InvoiceEditor invoice={i} onClose={() => setEditing(false)} />
  const rows = [
    [
      t("Packs", "Số gói"),
      line?.qty,
      allowed,
      net !== undefined && units ? net / units : i.qty,
      order && line && units && net !== undefined
        ? (net + used - acceptedUnits(w, order, line)) / units
        : undefined,
    ],
    [
      t("Net price per pack", "Đơn giá trước thuế"),
      line && money(line.price),
      undefined,
      money(i.price),
      line && money(i.price - line.price),
    ],
    [
      t("Net amount", "Tiền trước thuế"),
      expected && money(expected.subtotal),
      undefined,
      paid && money(paid.subtotal),
      expected && paid && money(paid.subtotal - expected.subtotal),
    ],
    [
      t("Tax (5%)", "Thuế (5%)"),
      expected && money(expected.tax),
      undefined,
      paid && money(paid.tax),
      expected && paid && money(paid.tax - expected.tax),
    ],
    [
      t("Total", "Tổng cộng"),
      expected && money(expected.total),
      undefined,
      money(i.total),
      variance === undefined ? undefined : money(variance),
    ],
  ]
  const heads = [
    t("Order", "Đơn hàng"),
    t("Accepted", "Đã nhận"),
    t("Invoice", "Hóa đơn"),
    t("Variance", "Chênh lệch"),
  ]
  return (
    <>
      <PageHeader
        title={i.number}
        subtitle={[i.id, order && nameOf(w.suppliers, order.supplier), date(i.created), "v" + i.version]
          .filter(Boolean)
          .join(" · ")}
      >
        <Status value={i.status} />
        {i.source && (
          <Button asChild variant="outline">
            <Link href={"/documents/" + i.source}>
              <FileText />
              {t("Source", "Chứng từ")}
            </Link>
          </Button>
        )}
        {finance && !resolved && !i.credits?.length && (
          <Button variant="outline" onClick={() => setEditing(true)}>
            {t("Correct invoice", "Điều chỉnh hóa đơn")}
          </Button>
        )}
      </PageHeader>
      <div className="buy-layout">
        <div className="stack">
          <section className="panel stack">
            <div className="between">
              <h2>{t("Three-way match", "Đối soát ba bên")}</h2>
              {order && (
                <Link className="link" href={"/purchase-orders/" + order.id}>
                  {order.id} · {order.title}
                </Link>
              )}
            </div>
            <Sku id={i.sku} version={line?.skuVersion} />
            <div className="table-wrap buy-comparison">
              <table>
                <thead>
                  <tr>
                    <th>{t("Measure", "Chỉ tiêu")}</th>
                    {heads.map((h) => (
                      <th key={h}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map(([label, ...values]) => (
                    <tr key={label}>
                      <th scope="row">{label}</th>
                      {values.map((v, index) => (
                        <td className="numeric" data-label={heads[index]} key={index}>
                          {v ?? "—"}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="muted small">
              {t(
                "Pack counts include linked credits. Original invoice amounts are preserved. Variance compares net packs against accepted packs after other invoices.",
                "Số gói đã trừ điều chỉnh. Giá trị hóa đơn gốc được giữ nguyên. Chênh lệch dựa trên số đã nhận còn lại sau các hóa đơn khác.",
              )}
            </p>
          </section>
          <section className="panel stack">
            <div className="between">
              <h3>{t("Posted receipts", "Phiếu đã ghi sổ")}</h3>
              <span className="muted small">
                {t("Other invoices · base units", "Hóa đơn khác · đơn vị cơ sở")} · {used}
              </span>
            </div>
            {receipts.length ? (
              receipts.map((r) => (
                <div className="between" key={r.id}>
                  <Link className="link" href={"/receipts/" + r.id}>
                    {r.id} · {r.lot}
                  </Link>
                  <div className="row">
                    {r.qty} {t("packs", "gói")}
                    <Status value={r.condition} />
                    {returned(w, r) > 0 && (
                      <span>
                        {t("Returned units", "Số lượng trả")} · {returned(w, r)}
                      </span>
                    )}
                  </div>
                </div>
              ))
            ) : (
              <p className="muted">
                {t("No posted receipts for this SKU.", "SKU này chưa có phiếu đã ghi sổ.")}
              </p>
            )}
          </section>
        </div>
        <aside className="panel stack">
          <h3>{t("Reconciliation", "Đối soát")}</h3>
          {issue && <Issue code={issue} />}
          {units && <CreditNotes key={i.version} invoice={i} units={units} />}
          {i.reason && <p className="notice">{i.reason}</p>}
          <div className="between">
            {t("Variance", "Chênh lệch")}
            <strong>{variance === undefined ? "—" : money(variance)}</strong>
          </div>
          <p className="notice">
            {t(
              "Accepting an invoice records reconciliation only. No payment is initiated.",
              "Chấp nhận hóa đơn chỉ ghi nhận đối soát. Không phát sinh thanh toán.",
            )}
          </p>
          {finance && !resolved && (
            <>
              {!issue && i.status === "MATCHED" ? (
                <p className="notice success">{t("Ready for acceptance", "Sẵn sàng chấp nhận")}</p>
              ) : (
                <Button disabled={pending} onClick={() => act("purchasing.invoice.reconcile", { id: i.id })}>
                  {t("Reconcile", "Đối soát")}
                </Button>
              )}
              <Confirm
                operation="invoice.accept"
                label={t("Accept invoice", "Chấp nhận hóa đơn")}
                data={{ id: i.id }}
                disabled={!!issue || i.status !== "MATCHED"}
              >
                {summary}
                <p>
                  {t(
                    "No payment will be initiated. This locks the invoice and allocates the accepted packs.",
                    "Không phát sinh thanh toán. Hóa đơn sẽ được khóa và số gói đã nhận sẽ được phân bổ.",
                  )}
                </p>
              </Confirm>
              <Confirm
                operation="invoice.reject"
                danger
                reason
                label={t("Reject invoice", "Từ chối hóa đơn")}
                data={{ id: i.id }}
              >
                {summary}
              </Confirm>
            </>
          )}
        </aside>
      </div>
    </>
  )
}

export function Invoices({ id }: { id?: string }) {
  const { w, t, date, money, can } = useApp()
  const title = t("Invoices", "Hóa đơn")
  const create = t("New invoice", "Tạo hóa đơn")
  const invoice = w.invoices.find((i) => i.id === id)
  if (id)
    return (
      <>
        <Back href="/invoices">{title}</Back>
        {id === "new" && can("Finance") ? (
          <>
            <PageHeader title={create} />
            <InvoiceEditor />
          </>
        ) : invoice ? (
          <InvoiceDetails invoice={invoice} />
        ) : (
          <Missing />
        )}
      </>
    )
  return (
    <>
      <PageHeader title={title}>
        {can("Finance") && (
          <Button asChild>
            <Link href="/invoices/new">
              <Plus />
              {create}
            </Link>
          </Button>
        )}
      </PageHeader>
      <Grid
        rows={w.invoices}
        placeholder={t("Search invoices, orders or SKU", "Tìm hóa đơn, đơn hàng hoặc SKU")}
        search={(i) => [i.number, i.order, i.id, i.sku].join(" ")}
        heads={[
          t("Invoice", "Hóa đơn"),
          t("Order", "Đơn hàng"),
          "SKU",
          t("Date", "Ngày"),
          t("Amount", "Số tiền"),
          t("Status", "Trạng thái"),
        ]}
        render={(i) => (
          <>
            <td>
              <Link className="link" href={"/invoices/" + i.id}>
                {i.number}
              </Link>
              <div className="muted small">{i.id}</div>
            </td>
            <td>{i.order}</td>
            <td>
              <Sku
                id={i.sku}
                version={
                  w.orders.find((o) => o.id === i.order)?.lines.find((l) => l.sku === i.sku)?.skuVersion
                }
              />
            </td>
            <td>{date(i.created)}</td>
            <td className="numeric">{money(i.total)}</td>
            <td>
              <Status value={i.status} />
              {creditOptions(w, i).length > 0 && (
                <p className="small">{t("Credit required", "Cần điều chỉnh")}</p>
              )}
            </td>
          </>
        )}
      />
    </>
  )
}
