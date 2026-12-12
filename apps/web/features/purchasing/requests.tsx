import { useState } from "react"
import Link from "next/link"
import { Plus, Trash2, Split } from "lucide-react"
import { Badge, Button, Empty, PageHeader, Status } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { Demand } from "@/lib/model"
import { demandLeft, eligible, estimate, today } from "./calculations"
import {
  Back,
  Confirm,
  Grid,
  Issue,
  Missing,
  MoneySummary,
  nameOf,
  Sku,
  useLeavePrompt,
  WarehouseField,
} from "./common"

function DemandEditor({ request, onDirty }: { request?: Demand; onDirty?: (dirty: boolean) => void }) {
  const { w, t, act, go, pending } = useApp()
  const [lines, setLines] = useState(request?.lines ?? [{ sku: "", qty: 1 }])
  const [warehouse, setWarehouse] = useState(
    request?.warehouse ?? w.warehouses.find((h) => h.active)?.id ?? "",
  )
  const [dirty, markDirty] = useState(false)
  const setDirty = (value: boolean) => {
    markDirty(value)
    onDirty?.(value)
  }
  useLeavePrompt(dirty)
  const duplicate = new Set(lines.map((l) => l.sku)).size !== lines.length
  return (
    <form
      className="panel stack"
      onChange={() => setDirty(true)}
      onSubmit={async (e) => {
        e.preventDefault()
        const data = new FormData(e.currentTarget)
        const result = await act("purchasing.request.save", {
          id: request?.id,
          title: data.get("title"),
          warehouse,
          needBy: data.get("needBy") || undefined,
          lines,
        })
        if (result) {
          setDirty(false)
          if (result.href) go(result.href)
        }
      }}
    >
      <div className="fields">
        <label className="field">
          {t("Request title", "Tên đề nghị")}
          <input name="title" required maxLength={160} defaultValue={request?.title} />
        </label>
        <WarehouseField value={warehouse} onChange={setWarehouse} />
        <label className="field">
          {t("Needed by (optional)", "Ngày cần hàng (tùy chọn)")}
          <input type="date" name="needBy" min={today()} defaultValue={request?.needBy} />
        </label>
      </div>
      <div className="between">
        <h2>{t("Requested products", "Sản phẩm đề nghị")}</h2>
        <Button
          variant="outline"
          disabled={lines.length >= 100}
          onClick={() => {
            setLines([...lines, { sku: "", qty: 1 }])
            setDirty(true)
          }}
        >
          <Plus />
          {t("Add line", "Thêm dòng")}
        </Button>
      </div>
      {lines.map((line, i) => (
        <div key={i} className="buy-line">
          <label className="field">
            SKU
            <select
              value={line.sku}
              required
              onChange={(e) => setLines(lines.map((l, j) => (j === i ? { ...l, sku: e.target.value } : l)))}
            >
              <option value="">{t("Choose an exact SKU", "Chọn đúng SKU")}</option>
              {w.products
                .filter((p) => p.active)
                .map((p) => (
                  <option value={p.id} key={p.id}>
                    {[p.name, p.id, p.pack, p.manufacturer].join(" · ")}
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
              value={line.qty || ""}
              onChange={(e) =>
                setLines(lines.map((l, j) => (j === i ? { ...l, qty: Number(e.target.value) } : l)))
              }
            />
          </label>
          <Button
            variant="ghost"
            size="icon"
            aria-label={t("Remove line", "Xóa dòng") + " " + (i + 1)}
            disabled={lines.length === 1}
            onClick={() => {
              setLines(lines.filter((_, j) => i !== j))
              setDirty(true)
            }}
          >
            <Trash2 />
          </Button>
        </div>
      ))}
      {duplicate && <Issue code="DUPLICATE_SKU" />}
      <div className="actions">
        <Button type="submit" disabled={pending || duplicate}>
          {t("Save draft", "Lưu nháp")}
        </Button>
      </div>
    </form>
  )
}

function Sourcing({ r }: { r: Demand }) {
  const { w, t, money, date } = useApp()
  const [quantities, setQuantities] = useState<Record<string, number>>({})
  const [selected, setSelected] = useState("")
  const [version] = useState(w.version)
  const remaining = demandLeft(w, r)
  const active = remaining.find((l) => l.sku === selected) ?? remaining.find((l) => l.qty > 0) ?? remaining[0]
  const offers = w.offers.filter((o) => o.sku === active?.sku).sort((a, b) => a.price - b.price)
  const chosen = w.offers.filter((o) => quantities[o.id])
  const selectedLines = chosen.map((o) => ({ offer: o.id, qty: quantities[o.id], offerVersion: o.version }))
  const groups = Array.from(new Set(chosen.map((o) => o.supplier)), (supplier) => {
    const lines = chosen
      .filter((o) => o.supplier === supplier)
      .map((o) => ({ sku: o.sku, qty: quantities[o.id], price: o.price }))
    return { supplier, lines, amounts: estimate(lines) }
  })
  const left = (line: { sku: string; qty: number }) =>
    line.qty - chosen.filter((o) => o.sku === line.sku).reduce((n, o) => n + quantities[o.id], 0)
  const stale = w.version !== version
  const duplicate = groups.some((g) => new Set(g.lines.map((l) => l.sku)).size !== g.lines.length)
  const invalid =
    stale ||
    duplicate ||
    !chosen.length ||
    remaining.some((l) => left(l) < 0) ||
    chosen.some((o) => !eligible(w, o, quantities[o.id])) ||
    groups.some((g) => !g.amounts)
  useLeavePrompt(Boolean(chosen.length))
  return (
    <div className="buy-source">
      <aside className="panel stack">
        <h3>{t("Remaining packs", "Số gói còn lại")}</h3>
        {remaining.map((line) => (
          <Button
            key={line.sku}
            className="buy-choice"
            variant={active === line ? "primary" : "outline"}
            onClick={() => setSelected(line.sku)}
          >
            {line.sku}
            <strong>
              {left(line)} / {line.qty}
            </strong>
          </Button>
        ))}
      </aside>
      <section className="stack">
        <div className="panel stack">
          <Sku id={active.sku} />
          <span className="small muted">
            {t(
              "Net VND per pack · 5% tax · No shipping fee",
              "VND trước thuế mỗi gói · Thuế 5% · Miễn phí vận chuyển",
            )}
          </span>
          {offers.map((o) => {
            const ok = eligible(w, o, o.moq) && o.moq <= active.qty
            const qty = quantities[o.id] ?? 0
            return (
              <div className="buy-offer" key={o.id}>
                <div className="between">
                  <strong>{nameOf(w.suppliers, o.supplier)}</strong>
                  <strong className="numeric">{money(o.price)}</strong>
                </div>
                <div className="between small muted">
                  <span>
                    {o.id} · v{o.version}
                  </span>
                  <span>
                    {t("Valid through", "Hiệu lực đến")} {date(o.until)}
                  </span>
                </div>
                <div className="between">
                  <span>
                    {t("Minimum", "Tối thiểu")} {o.moq} · {t("Available", "Khả dụng")} {o.available} ·{" "}
                    {o.days} {t("days", "ngày")}
                  </span>
                  {ok ? (
                    <label className="row">
                      {t("Allocate", "Phân bổ")}
                      <input
                        type="number"
                        className="buy-qty"
                        min={0}
                        max={Math.min(o.available, active.qty)}
                        value={qty || ""}
                        aria-label={t("Allocate", "Phân bổ") + " " + o.id}
                        placeholder="0"
                        onChange={(e) => setQuantities({ ...quantities, [o.id]: Number(e.target.value) })}
                      />
                    </label>
                  ) : (
                    <Badge tone="warning">
                      {o.until < today() ? t("Expired", "Hết hạn") : t("Ineligible", "Không đủ điều kiện")}
                    </Badge>
                  )}
                </div>
                {!!qty && !eligible(w, o, qty) && <Issue code="OFFER_INVALID" />}
              </div>
            )
          })}
          {!offers.length && (
            <Empty title={t("No offers for this SKU", "Chưa có báo giá cho SKU này")}>
              <Link className="link" href="/offers">
                {t("Browse offers", "Xem báo giá")}
              </Link>
            </Empty>
          )}
        </div>
      </section>
      <aside className="panel stack">
        <h3>{t("Allocation", "Phân bổ")}</h3>
        {!groups.length && (
          <p className="muted">
            {t(
              "Enter packs to compare totals by supplier.",
              "Nhập số gói để so sánh tổng tiền theo nhà cung cấp.",
            )}
          </p>
        )}
        {groups.map((g) => (
          <div key={g.supplier}>
            <strong>{nameOf(w.suppliers, g.supplier)}</strong>
            {g.amounts ? <MoneySummary amounts={g.amounts} /> : <Issue code="AMOUNT_INVALID" />}
          </div>
        ))}
        {duplicate && <Issue code="DUPLICATE_SKU" />}
        {remaining.some((l) => left(l) < 0) && <Issue code="ALLOCATION" />}
        {stale && <Issue code="STALE_TERMS" />}
        <Confirm
          label={t("Create draft orders", "Tạo đơn nháp")}
          operation="request.source"
          disabled={invalid}
          data={{ id: r.id, lines: selectedLines }}
        >
          <strong>
            {r.id} · {nameOf(w.warehouses, r.warehouse)}
          </strong>
          {groups.map((g) => (
            <div key={g.supplier}>
              <h3>{nameOf(w.suppliers, g.supplier)}</h3>
              {g.lines.map((l) => (
                <p key={l.sku}>
                  {l.sku} · {l.qty} × {money(l.price)}
                </p>
              ))}
              {g.amounts && <MoneySummary amounts={g.amounts} />}
            </div>
          ))}
        </Confirm>
      </aside>
    </div>
  )
}

export function Requests({ id, sourcing }: { id?: string; sourcing: boolean }) {
  const { w, t, date, go } = useApp()
  const [dirty, setDirty] = useState(false)
  const r = w.requests.find((item) => item.id === id)
  const title = t("Purchase requests", "Đề nghị mua hàng")
  const create = t("New request", "Tạo đề nghị")
  if (!id)
    return (
      <>
        <PageHeader title={title}>
          <Button asChild>
            <Link href="/purchase-requests/new">
              <Plus />
              {create}
            </Link>
          </Button>
        </PageHeader>
        <Grid
          rows={w.requests}
          placeholder={t("Search requests or SKUs", "Tìm đề nghị hoặc SKU")}
          search={(r) => [r.title, r.id, ...r.lines.map((l) => l.sku)].join(" ")}
          heads={[
            t("Request", "Đề nghị"),
            t("Warehouse", "Kho"),
            "SKU",
            t("Packs", "Số gói"),
            t("Created", "Ngày tạo"),
            t("Status", "Trạng thái"),
          ]}
          render={(r) => (
            <>
              <td>
                <Link className="link" href={"/purchase-requests/" + r.id}>
                  {r.title}
                </Link>
                <div className="muted small">{r.id}</div>
              </td>
              <td>{nameOf(w.warehouses, r.warehouse)}</td>
              <td>{r.lines.length}</td>
              <td>{r.lines.reduce((n, l) => n + l.qty, 0)}</td>
              <td>{date(r.created)}</td>
              <td>
                <Status value={r.status} />
              </td>
            </>
          )}
        />
      </>
    )
  if (id === "new")
    return (
      <>
        <Back href="/purchase-requests">{title}</Back>
        <PageHeader title={create} />
        <DemandEditor />
      </>
    )
  if (!r) return <Missing />
  const linked = w.orders.filter((o) => o.request === r.id || o.id === r.order)
  const source = w.documents.find((d) => d.target === "/purchase-requests/" + r.id)
  const draft = r.status === "DRAFT"
  const open = r.status === "OPEN"
  return (
    <>
      <Back href="/purchase-requests">{title}</Back>
      <PageHeader
        title={r.title}
        subtitle={[r.id, nameOf(w.warehouses, r.warehouse), date(r.created), r.needBy && date(r.needBy)]
          .filter(Boolean)
          .join(" · ")}
      >
        <Status value={r.status} />
        {(draft || open) && !linked.some((o) => o.status !== "CANCELLED") && (
          <Confirm
            danger
            reason
            operation="request.cancel"
            data={{ id }}
            label={t("Cancel request", "Hủy đề nghị")}
          >
            {r.id} · {r.title}
          </Confirm>
        )}
        {draft && (
          <Confirm
            disabled={dirty}
            label={t("Open for sourcing", "Mở tìm nguồn")}
            operation="request.open"
            data={{ id }}
            onDone={() => go("/purchase-requests/" + id + "/sourcing")}
          >
            {t(
              "Lock the saved request lines for sourcing.",
              "Khóa các dòng đề nghị đã lưu để tìm nguồn hàng.",
            )}{" "}
            {r.id}
          </Confirm>
        )}
        {open && !sourcing && (
          <Button asChild>
            <Link href={"/purchase-requests/" + id + "/sourcing"}>
              <Split />
              {t("Compare and allocate", "So sánh và phân bổ")}
            </Link>
          </Button>
        )}
      </PageHeader>
      {source && (
        <Link className="link" href={"/documents/" + source.id}>
          {source.name}
        </Link>
      )}
      {draft && dirty && (
        <p className="notice">
          {t(
            "Save your changes before opening the request for sourcing.",
            "Lưu thay đổi trước khi mở đề nghị tìm nguồn hàng.",
          )}
        </p>
      )}
      {draft ? (
        <DemandEditor key={r.version} request={r} onDirty={setDirty} />
      ) : open && sourcing ? (
        <Sourcing key={r.version} r={r} />
      ) : (
        <div className="panel stack">
          {r.lines.map((l) => (
            <div key={l.sku} className="between">
              <Sku id={l.sku} />
              <strong>
                {l.qty} {t("packs", "gói")}
              </strong>
            </div>
          ))}
        </div>
      )}
      {!!linked.length && (
        <section className="panel stack">
          <h2>{t("Linked orders", "Đơn mua hàng liên kết")}</h2>
          {linked.map((o) => (
            <div className="between" key={o.id}>
              <Link className="link" href={"/purchase-orders/" + o.id}>
                {o.id} · {nameOf(w.suppliers, o.supplier)}
              </Link>
              <Status value={o.status} />
            </div>
          ))}
        </section>
      )}
    </>
  )
}
