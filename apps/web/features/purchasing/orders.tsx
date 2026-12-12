import { useState } from "react"
import Link from "next/link"
import { Clock3, Plus, Printer } from "lucide-react"
import { Badge, Button, PageHeader, Status } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { Order } from "@/lib/model"
import {
  billed,
  billedUnits,
  acceptedUnits,
  posted,
  returned,
  canClose,
  isParticipant,
  received,
  remaining,
  validOrder,
} from "./calculations"
import { Back, Confirm, Grid, Issue, Missing, MoneySummary, nameOf, Sku } from "./common"
import { OrderEditor } from "./order-editor"

function Actions({ o, onEdit }: { o: Order; onEdit: () => void }) {
  const { t, w, actor, can, money } = useApp()
  const buyer = can("Buyer")
  const manage = can("Buyer", "Approver")
  const data = { id: o.id }
  const summary = (
    <strong>
      {o.id} · {nameOf(w.suppliers, o.supplier)} · {money(o.total)}
    </strong>
  )
  return (
    <>
      {manage && ["DRAFT", "SUBMITTED", "APPROVED", "DISPATCHED"].includes(o.status) && (
        <Confirm danger reason operation="order.cancel" data={data} label={t("Cancel order", "Hủy đơn")}>
          {summary}
          <p>
            {t(
              "This cancels the order and releases linked demand. Supplier cancellation is simulated.",
              "Đơn bị hủy và số lượng sẽ được phân bổ lại. Hủy với nhà cung cấp chỉ là mô phỏng.",
            )}
          </p>
        </Confirm>
      )}
      {o.status === "DRAFT" && buyer && (
        <>
          <Button variant="outline" onClick={onEdit}>
            {t("Edit draft", "Sửa bản nháp")}
          </Button>
          <Confirm
            data={data}
            label={t("Submit for approval", "Gửi phê duyệt")}
            operation="order.submit"
            disabled={!validOrder(w, o)}
          >
            {summary}
            <p>
              {t("Locks the saved order for independent review.", "Khóa đơn đã lưu để phê duyệt độc lập.")}
            </p>
          </Confirm>
        </>
      )}
      {buyer && ["SUBMITTED", "APPROVED", "REJECTED"].includes(o.status) && (
        <Confirm
          secondary
          reason
          operation="order.revise"
          label={o.status === "SUBMITTED" ? t("Withdraw", "Rút đơn") : t("Revise order", "Chỉnh sửa đơn")}
          data={data}
        >
          {summary}
          <p>
            {t(
              "Create a new draft revision. Any prior approvals will no longer apply.",
              "Tạo phiên bản nháp mới. Các phê duyệt trước đó sẽ hết hiệu lực.",
            )}
          </p>
        </Confirm>
      )}
      {o.status === "SUBMITTED" && can("Approver") && (
        <Button asChild>
          <Link href="/approvals">{t("Open approvals", "Mở phê duyệt")}</Link>
        </Button>
      )}
      {o.status === "APPROVED" && manage && (
        <Confirm
          operation="order.dispatch"
          data={data}
          disabled={!validOrder(w, o)}
          label={t("Simulate dispatch", "Mô phỏng gửi đơn")}
        >
          {summary}
          <p>
            {t(
              "Creates a simulated reference. No supplier will be contacted.",
              "Tạo mã gửi mô phỏng. Không liên hệ nhà cung cấp.",
            )}
          </p>
        </Confirm>
      )}
      {o.status === "PARTIALLY_RECEIVED" && !o.residual && buyer && (
        <Confirm
          secondary
          reason
          operation="order.residual"
          data={data}
          label={t("Cancel remaining packs", "Hủy số gói còn lại")}
        >
          {summary}
          <p>
            {t(
              "Request independent approval to cancel all remaining packs.",
              "Yêu cầu phê duyệt độc lập để hủy toàn bộ số gói còn lại.",
            )}
          </p>
          {o.lines.map((l) => (
            <p key={l.sku}>
              {l.sku} · {remaining(w, o, l)}
            </p>
          ))}
        </Confirm>
      )}
      {o.residual && !o.residual.by && can("Approver") && (
        <Confirm
          operation="order.approveResidual"
          data={data}
          disabled={isParticipant(o, actor.id) || o.residual.requestedBy === actor.id}
          label={t("Approve cancellation", "Duyệt hủy phần còn lại")}
        >
          {summary}
          <p>{o.residual.reason}</p>
          {o.residual.lines.map((l) => (
            <p key={l.sku}>
              {l.sku} · {l.qty}
            </p>
          ))}
        </Confirm>
      )}
      {can("Warehouse") && ["DISPATCHED", "PARTIALLY_RECEIVED"].includes(o.status) && (
        <Button asChild>
          <Link href={"/receipts/new?order=" + o.id}>{t("Receive goods", "Nhận hàng")}</Link>
        </Button>
      )}
      {can("Finance") && ["DISPATCHED", "PARTIALLY_RECEIVED", "RECEIVED"].includes(o.status) && (
        <Button asChild variant="outline">
          <Link href={"/invoices/new?order=" + o.id}>{t("New invoice", "Tạo hóa đơn")}</Link>
        </Button>
      )}
      {o.status === "RECEIVED" && buyer && (
        <Confirm
          operation="order.close"
          disabled={!canClose(w, o)}
          data={data}
          label={t("Close order", "Đóng đơn")}
        >
          {summary}
          <p>{t("This completes the order and locks it against changes.", "Hoàn tất và khóa đơn hàng.")}</p>
        </Confirm>
      )}
    </>
  )
}

function History({ o }: { o: Order }) {
  const { w, t, money, date } = useApp()
  const activity = w.audit.filter((a) => a.target === o.id)
  const stepNames: Record<string, string> = {
    Submitted: "Đã gửi",
    "Procurement review": "Duyệt mua hàng",
    "Final approval": "Phê duyệt cuối",
  }
  return (
    <aside className="stack">
      <div className="panel stack">
        <h3>{t("Order summary", "Tổng quan đơn")}</h3>
        <MoneySummary amounts={o} />
      </div>
      <section className="panel stack">
        <h3 className="row">
          <Clock3 size={17} />
          {t("Activity", "Hoạt động")}
        </h3>
        <div className="buy-history">
          <div>
            {t("Created", "Đã tạo")} · {nameOf(w.members, o.author)}
            <p className="muted small">{date(o.created)}</p>
          </div>
          {o.steps?.map((s, i) => {
            const rejected = o.status === "REJECTED" && o.steps?.findIndex((step) => !step.by) === i
            const by = rejected ? o.decidedBy : s.by
            const at = rejected ? o.decidedAt : s.at
            return (
              <div key={i}>
                {t(s.title, stepNames[s.title] ?? s.title)} ·{" "}
                {by ? nameOf(w.members, by) : t("Pending", "Chờ duyệt")}
                {rejected && <Status value="REJECTED" />}
                {at && <p className="muted small">{date(at)}</p>}
              </div>
            )
          })}
          {o.dispatchRef && (
            <div>
              {t("Simulated dispatch", "Mô phỏng gửi đơn")}
              <p className="muted small">{o.dispatchRef}</p>
            </div>
          )}
          {w.receipts
            .filter((r) => r.order === o.id)
            .map((r) => (
              <div key={r.id}>
                <Link className="link" href={"/receipts/" + r.id}>
                  {r.id} · {r.qty} {t("packs", "gói")}
                </Link>
                <div>
                  <Status value={r.status} />
                </div>
              </div>
            ))}
          <InvoiceLinks order={o.id} />
        </div>
        {!!o.history?.length && (
          <div className="stack">
            <h3>{t("Prior versions", "Phiên bản trước")}</h3>
            {o.history.toReversed().map((h) => (
              <details key={h.version}>
                <summary>
                  v{h.version} · <Status value={h.status} /> · {money(h.total)}
                </summary>
                <p className="muted small">
                  {date(h.at)} · {nameOf(w.members, h.actor)}
                </p>
                {h.lines.map((l) => (
                  <p className="small" key={l.sku}>
                    {l.sku} v{l.skuVersion} · {l.qty} × {money(l.price)}
                  </p>
                ))}
                {h.reason && <p>{h.reason}</p>}
              </details>
            ))}
          </div>
        )}
        {!!activity.length && (
          <details>
            <summary>
              {t("Audit events", "Nhật ký")} ({activity.length})
            </summary>
            {activity.map((a) => (
              <p key={a.id} className="small">
                {date(a.time)} · {nameOf(w.members, a.actor)} · {a.action} {a.reason}
              </p>
            ))}
          </details>
        )}
      </section>
    </aside>
  )
}

function InvoiceLinks({ order }: { order: string }) {
  const { w, can } = useApp()
  if (!can("Buyer", "Finance")) return null
  return w.invoices
    .filter((i) => i.order === order)
    .map((i) => (
      <div key={i.id}>
        <Link className="link" href={"/invoices/" + i.id}>
          {i.id} · {i.number}
        </Link>
        <div>
          <Status value={i.status} />
        </div>
      </div>
    ))
}

function OrderDetails({ o }: { o: Order }) {
  const { w, t, money, date, can } = useApp()
  const [editing, setEditing] = useState(false)
  const title = t("Purchase orders", "Đơn mua hàng")
  if (editing && o.status === "DRAFT")
    return (
      <>
        <Back href="/purchase-orders">{title}</Back>
        <PageHeader title={o.id} />
        <OrderEditor order={o} onClose={() => setEditing(false)} />
      </>
    )
  return (
    <>
      <Back href="/purchase-orders">{title}</Back>
      <PageHeader title={o.title} subtitle={[o.id, "v" + o.version, date(o.created)].join(" · ")}>
        <Status value={o.status} />
        {o.priority && <Badge tone="priority">{t("Priority", "Ưu tiên")}</Badge>}
        <Button
          size="icon"
          variant="outline"
          aria-label={t("Print order", "In đơn hàng")}
          onClick={() => window.print()}
        >
          <Printer />
        </Button>
      </PageHeader>
      <div className="between buy-actions">
        <span className="small muted">
          {t("SIMULATION · No supplier contacted", "MÔ PHỎNG · Không liên hệ nhà cung cấp")}
        </span>
        <div className="row">
          <Actions o={o} onEdit={() => setEditing(true)} />
        </div>
      </div>
      {["DRAFT", "SUBMITTED", "APPROVED"].includes(o.status) && !validOrder(w, o) && (
        <Issue code="STALE_TERMS" />
      )}
      {o.reason && <p className="notice warning">{o.reason}</p>}
      {o.residual && (
        <div className="notice warning">
          {o.residual.by
            ? t("Remaining packs cancelled", "Đã hủy số gói còn lại")
            : t("Cancellation pending independent review", "Chờ duyệt hủy độc lập")}{" "}
          · {o.residual.reason} · {o.residual.lines.map((l) => l.sku + " × " + l.qty).join(", ")}
        </div>
      )}
      {o.status === "RECEIVED" && !canClose(w, o) && <Issue code="OPEN_ITEMS" />}
      <div className="buy-layout">
        <div className="stack">
          <section className="panel stack">
            <div className="fields">
              <div>
                <span className="small muted">{t("Supplier", "Nhà cung cấp")}</span>
                <h3>{nameOf(w.suppliers, o.supplier)}</h3>
              </div>
              <div>
                <span className="small muted">{t("Warehouse", "Kho")}</span>
                <h3>{nameOf(w.warehouses, o.warehouse)}</h3>
              </div>
            </div>
            {o.note && <p>{o.note}</p>}
            {o.request && can("Buyer") && (
              <Link href={"/purchase-requests/" + o.request} className="link">
                {o.request}
              </Link>
            )}
          </section>
          <section className="panel stack">
            <h2>{t("Order lines", "Chi tiết đơn")}</h2>
            {o.lines.map((line) => {
              const offer = w.offers.find((item) => item.id === line.offer)
              const returnedUnits = posted(w, o, line.sku).reduce((sum, r) => sum + returned(w, r), 0)
              const outstanding = billedUnits(w, o, line) - acceptedUnits(w, o, line)
              return (
                <div className="buy-offer" key={line.sku}>
                  <div className="between">
                    <Sku id={line.sku} version={line.skuVersion} />
                    <strong>{money(line.qty * line.price)}</strong>
                  </div>
                  <div className="between">
                    <span>
                      {line.qty} × {money(line.price)}
                    </span>
                    <span className="small muted">
                      {line.offer} v{line.offerVersion} · SKU v{line.skuVersion}
                    </span>
                  </div>
                  {offer?.source &&
                    w.documents.some((d) => d.id === offer.source) &&
                    can("Buyer", "Warehouse", "Finance") && (
                      <Link className="link" href={"/documents/" + offer.source}>
                        {offer.source}
                      </Link>
                    )}
                  {returnedUnits > 0 && (
                    <div className="notice warning">
                      {t("Returned units", "Đã trả")} · {returnedUnits}
                      {can("Finance", "Buyer") && outstanding > 0 && (
                        <p>
                          {t(
                            "Link a supplier credit before closing",
                            "Liên kết điều chỉnh trước khi đóng đơn",
                          )}{" "}
                          · {outstanding} {t("units", "đơn vị")}
                        </p>
                      )}
                    </div>
                  )}
                  <div className="buy-progress">
                    <span>
                      {t("Ordered", "Đã đặt")} <strong>{line.qty}</strong>
                    </span>
                    <span>
                      {t("Received", "Đã nhận")} <strong>{received(w, o, line.sku)}</strong>
                    </span>
                    <span>
                      {t("Remaining", "Còn lại")} <strong>{remaining(w, o, line)}</strong>
                    </span>
                    {can("Finance", "Buyer") && (
                      <span>
                        {t("Billed", "Đã đối soát")} <strong>{billed(w, o, line.sku)}</strong>
                      </span>
                    )}
                  </div>
                </div>
              )
            })}
          </section>
        </div>
        <History o={o} />
      </div>
    </>
  )
}

export function Orders({ id }: { id?: string }) {
  const { w, t, money, can, date } = useApp()
  const title = t("Purchase orders", "Đơn mua hàng")
  const create = t("New order", "Tạo đơn hàng")
  if (id === "new")
    return (
      <>
        <Back href="/purchase-orders">{title}</Back>
        <PageHeader title={create} />
        <OrderEditor />
      </>
    )
  const order = w.orders.find((o) => o.id === id)
  if (id) return order ? <OrderDetails o={order} /> : <Missing />
  return (
    <>
      <PageHeader title={title}>
        {can("Buyer") && (
          <Button asChild>
            <Link href="/purchase-orders/new">
              <Plus />
              {create}
            </Link>
          </Button>
        )}
      </PageHeader>
      <Grid
        rows={w.orders}
        search={(o) =>
          [o.title, o.id, nameOf(w.suppliers, o.supplier), ...o.lines.map((l) => l.sku)].join(" ")
        }
        placeholder={t("Search orders, supplier or SKU", "Tìm đơn hàng, nhà cung cấp hoặc SKU")}
        heads={[
          t("Order", "Đơn hàng"),
          t("Supplier", "Nhà cung cấp"),
          t("Warehouse", "Kho"),
          t("Created", "Ngày tạo"),
          t("Total", "Tổng cộng"),
          t("Status", "Trạng thái"),
        ]}
        render={(o) => (
          <>
            <td>
              <Link className="link" href={"/purchase-orders/" + o.id}>
                {o.title}
              </Link>
              <div className="small muted">
                {o.id} · {o.lines.length} SKU
              </div>
            </td>
            <td>{nameOf(w.suppliers, o.supplier)}</td>
            <td>{nameOf(w.warehouses, o.warehouse)}</td>
            <td>{date(o.created)}</td>
            <td className="numeric">{money(o.total)}</td>
            <td>
              <Status value={o.status} />
            </td>
          </>
        )}
      />
    </>
  )
}
