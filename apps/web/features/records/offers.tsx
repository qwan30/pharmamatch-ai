import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { useState } from "react"
import { ArrowLeftRight, ArrowRight, Pencil, Plus } from "lucide-react"
import { Badge, Button, Empty, Modal, PageHeader, Search, Tabs } from "@/components/ui"
import { useApp, type Translate } from "@/lib/app"
import type { Offer, Workspace } from "@/lib/model"
import { eligible, estimate, today } from "../purchasing/calculations"
import { Back, SkuSelect, SupplierFilter, Table } from "./shared"
import { matches } from "./format"

function OfferForm({ offer, onClose }: { offer?: Offer; onClose: () => void }) {
  const { t, act, pending } = useApp()
  const [sku, setSku] = useState(offer?.sku ?? "")
  const [supplier, setSupplier] = useState(offer?.supplier ?? "")
  const title = offer ? t("Revise offer", "Điều chỉnh báo giá") : t("New offer", "Tạo báo giá")
  return (
    <Modal
      open
      title={title}
      onClose={onClose}
      description={t(
        "Enter net VND per ordering pack. Tax is calculated at 5%.",
        "Nhập giá VND mỗi hộp trước thuế. Thuế tính theo mức 5%.",
      )}
    >
      <form
        className="stack"
        onSubmit={async (e) => {
          e.preventDefault()
          const data = new FormData(e.currentTarget)
          const values = Object.fromEntries(Array.from(data).map(([k, v]) => [k, k === "until" ? v : Number(v)]))
          if (
            await act(offer ? "records.updateOffer" : "records.createOffer", {
              ...values,
              id: offer?.id,
              sku,
              supplier,
            })
          )
            onClose()
        }}
      >
        {offer ? (
          <strong>
            {offer.id} · {offer.sku} · {offer.supplier}
          </strong>
        ) : (
          <>
            <label className="field">
              SKU
              <SkuSelect value={sku} onChange={setSku} required />
            </label>
            <label className="field">
              {t("Supplier", "Nhà cung cấp")}
              <SupplierFilter value={supplier} onChange={setSupplier} required active />
            </label>
          </>
        )}
        <label className="field">
          {t("Net price per pack (VND)", "Giá mỗi hộp trước thuế (VND)")}
          <input type="number" name="price" min={1} max={1000000000} defaultValue={offer?.price} required />
        </label>
        <div className="fields">
          <label className="field">
            {t("Minimum packs", "Số hộp tối thiểu")}
            <input type="number" name="moq" min={1} max={100000} defaultValue={offer?.moq ?? 1} required />
          </label>
          <label className="field">
            {t("Available packs", "Số hộp có sẵn")}
            <input type="number" name="available" min={0} max={100000} defaultValue={offer?.available} required />
          </label>
          <label className="field">
            {t("Lead time (days)", "Giao hàng (ngày)")}
            <input type="number" name="days" min={0} max={365} defaultValue={offer?.days} required />
          </label>
          <label className="field">
            {t("Valid through", "Hiệu lực đến")}
            <input type="date" name="until" min={today()} defaultValue={offer?.until} required />
          </label>
        </div>
        {offer && (
          <p className="notice warning">
            {t(
              "Saving creates a new version. Existing orders must be revalidated.",
              "Lưu sẽ tạo phiên bản mới. Đơn cũ cần được kiểm tra lại.",
            )}
          </p>
        )}
        <div className="actions">
          <Button variant="outline" onClick={onClose}>
            {t("Cancel", "Hủy")}
          </Button>
          <Button type="submit" disabled={pending}>
            {t("Save offer", "Lưu báo giá")}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
function unavailable(w: Workspace, o: Offer, t: Translate, qty: number) {
  if (o.until < today()) return t("Expired", "Hết hạn")
  if (!w.suppliers.some((s) => s.id === o.supplier && s.active))
    return t("Supplier inactive", "Nhà cung cấp đã ngừng hoạt động")
  if (!w.products.some((p) => p.id === o.sku && p.active && (o.skuVersion === undefined || p.version === o.skuVersion)))
    return t("SKU changed", "SKU đã thay đổi")
  if (qty < o.moq) return t("Below minimum", "Dưới mức tối thiểu")
  if (qty > o.available) return t("Insufficient stock", "Không đủ hàng")
  return t("Invalid quantity", "Số lượng không hợp lệ")
}
function Source({ offer }: { offer: Offer }) {
  const { t, can } = useApp()
  return offer.source ? (
    can("Reviewer", "Buyer", "Finance", "Warehouse") ? (
      <Link href={"/documents/" + offer.source} className="link">
        {offer.source}
      </Link>
    ) : (
      offer.source
    )
  ) : (
    t("Manual", "Nhập tay")
  )
}
export function OfferList({ sku, supplier, offers }: { sku?: string; supplier?: string; offers?: Offer[] }) {
  const { w, t, money, can } = useApp()
  const [editing, setEditing] = useState<Offer>()
  const rows = offers ?? w.offers.filter((o) => (!sku || o.sku === sku) && (!supplier || o.supplier === supplier))
  return (
    <>
      <Table
        rows={rows}
        head={
          <>
            <th>{t("Product / SKU", "Sản phẩm / SKU")}</th>
            <th>{t("Supplier", "Nhà cung cấp")}</th>
            <th className="numeric">{t("Net per pack", "Giá mỗi hộp")}</th>
            <th>{t("Min / available", "Tối thiểu / có sẵn")}</th>
            <th>{t("Lead time", "Thời gian giao")}</th>
            <th>{t("Valid through", "Hiệu lực đến")}</th>
            <th>{t("Source", "Nguồn")}</th>
            <th>{t("Actions", "Thao tác")}</th>
          </>
        }
        render={(o) => {
          const p = w.products.find((p) => p.id === o.sku)
          const s = w.suppliers.find((s) => s.id === o.supplier)
          const ok = eligible(w, o, o.moq)
          return (
            <tr key={o.id}>
              <td>
                <Link className="link rec-name" href={"/catalog/" + o.sku}>
                  {p?.name ?? o.sku}
                </Link>
                <div className="small muted">
                  {o.sku} · v{o.skuVersion ?? p?.version}
                </div>
              </td>
              <td>
                <Link className="link" href={"/suppliers/" + o.supplier}>
                  {s?.name}
                </Link>
                <div className="small muted">
                  {o.id} · v{o.version}
                </div>
              </td>
              <td className="numeric">
                <strong>{money(o.price)}</strong>
                <div className="small muted">{p?.pack}</div>
              </td>
              <td>
                {o.moq} / {o.available}
              </td>
              <td>
                {o.days} {t("days", "ngày")}
              </td>
              <td>
                {o.until}
                {!ok && (
                  <div>
                    <Badge tone="warning">{unavailable(w, o, t, o.moq)}</Badge>
                  </div>
                )}
              </td>
              <td>
                <Source offer={o} />
              </td>
              <td>
                <div className="rec-tools">
                  <Button size="icon" variant="ghost" asChild>
                    <Link href={"/offers/compare?sku=" + o.sku} aria-label={t("Compare ", "So sánh ") + o.sku}>
                      <ArrowLeftRight />
                    </Link>
                  </Button>
                  {can("Admin", "Buyer") && (
                    <Button
                      size="icon"
                      variant="ghost"
                      aria-label={t("Edit ", "Sửa ") + o.id}
                      disabled={!s?.active || !p?.active}
                      onClick={() => setEditing(o)}
                    >
                      <Pencil />
                    </Button>
                  )}
                </div>
              </td>
            </tr>
          )
        }}
      />
      {editing && <OfferForm offer={editing} onClose={() => setEditing(undefined)} />}
    </>
  )
}
export function Offers() {
  const { w, t, can } = useApp()
  const params = useSearchParams()
  const [supplier, setSupplier] = useState(params.get("supplier") ?? "")
  const [sku, setSku] = useState(params.get("sku") ?? "")
  const [search, setSearch] = useState(params.get("source") ?? "")
  const [filter, setFilter] = useState("")
  const [add, setAdd] = useState(false)
  const rows = w.offers.filter(
    (o) =>
      (!supplier || supplier === o.supplier) &&
      (!sku || sku === o.sku) &&
      matches(search, o.id, o.sku, o.source, w.products.find((p) => p.id === o.sku)?.name),
  )
  const active = rows.filter((o) => eligible(w, o, o.moq))
  return (
    <>
      <PageHeader
        title={t("Supplier offers", "Báo giá nhà cung cấp")}
        subtitle={t(
          "Net prices in VND per pack. Compare matching SKUs before sourcing.",
          "Giá mỗi hộp trước thuế tính bằng VND. So sánh cùng SKU trước khi chọn nguồn.",
        )}
      >
        <Button variant="outline" asChild>
          <Link href={"/offers/compare" + (sku ? "?sku=" + sku : "")}>
            <ArrowLeftRight />
            {t("Compare offers", "So sánh báo giá")}
          </Link>
        </Button>
        {can("Buyer", "Admin") && (
          <Button onClick={() => setAdd(true)}>
            <Plus />
            {t("New offer", "Tạo báo giá")}
          </Button>
        )}
      </PageHeader>
      <div className="panel stack">
        <Tabs
          items={[
            { value: "", label: t("All", "Tất cả"), count: rows.length },
            { value: "active", label: t("Active", "Có hiệu lực"), count: active.length },
            { value: "blocked", label: t("Unavailable", "Không khả dụng"), count: rows.length - active.length },
          ]}
          value={filter}
          onChange={setFilter}
        />
        <div className="toolbar">
          <Search
            value={search}
            onChange={setSearch}
            placeholder={t("Find offer or source", "Tìm báo giá hoặc nguồn")}
          />
          <SkuSelect value={sku} onChange={setSku} />
          <SupplierFilter value={supplier} onChange={setSupplier} />
        </div>
        <OfferList
          offers={
            filter === "active" ? active : filter === "blocked" ? rows.filter((o) => !eligible(w, o, o.moq)) : rows
          }
        />
      </div>
      {add && <OfferForm onClose={() => setAdd(false)} />}
    </>
  )
}
export function Compare() {
  const { w, t, money, can } = useApp()
  const params = useSearchParams()
  const [sku, setSku] = useState(params.get("sku") ?? w.products.find((p) => p.active)?.id ?? "")
  const [packs, setPacks] = useState(params.get("qty") ?? "1")
  const qty = Number(packs)
  const valid = Number.isSafeInteger(qty) && qty >= 1 && qty <= 100000
  const product = w.products.find((p) => p.id === sku)
  const rows = w.offers
    .filter((o) => o.sku === sku)
    .map((o) => ({ o, ok: valid && eligible(w, o, qty), total: valid ? estimate([{ qty, price: o.price }]) : null }))
    .sort(
      (a, b) =>
        Number(b.ok) - Number(a.ok) || a.o.price - b.o.price || a.o.days - b.o.days || a.o.id.localeCompare(b.o.id),
    )
  const best = rows.find((a) => a.ok)
  return (
    <>
      <Back href="/offers">{t("Supplier offers", "Báo giá nhà cung cấp")}</Back>
      <PageHeader
        title={t("Compare offers", "So sánh báo giá")}
        subtitle={t(
          "Exact SKU and order pack only. Totals include 5% tax. Shipping is unknown.",
          "Chỉ so sánh cùng SKU và quy cách. Tổng gồm thuế 5%. Chưa có phí giao hàng.",
        )}
      />
      <section className="panel stack">
        <div className="fields">
          <label className="field">
            SKU
            <SkuSelect required value={sku} onChange={setSku} />
          </label>
          <label className="field">
            {t("Requested packs", "Số hộp yêu cầu")}
            <input
              type="number"
              min={1}
              max={100000}
              required
              value={packs}
              onChange={(e) => setPacks(e.target.value)}
            />
          </label>
        </div>
        {product && (
          <div className="between">
            <div>
              <strong>
                {product.name} · {product.strength}
              </strong>
              <div className="muted small">
                {product.pack} · {product.manufacturer} · v{product.version}
              </div>
            </div>
            {valid && best && (
              <Badge tone="success">
                {rows.filter((r) => r.ok).length} {t("eligible offers", "báo giá phù hợp")}
              </Badge>
            )}
          </div>
        )}
        {!valid ? (
          <p className="notice warning">{t("Enter 1–100,000 whole packs.", "Nhập số hộp nguyên từ 1 đến 100.000.")}</p>
        ) : !rows.length ? (
          <Empty title={t("No offers for this SKU", "Chưa có báo giá cho SKU này")} />
        ) : (
          <>
            {!best && (
              <p className="notice warning">
                {t(
                  "No offer satisfies the full quantity. Check availability and minimum packs.",
                  "Không báo giá nào đáp ứng đủ số lượng. Kiểm tra hàng có sẵn và mức tối thiểu.",
                )}
              </p>
            )}
            <Table
              rows={rows}
              head={
                <>
                  <th>{t("Supplier", "Nhà cung cấp")}</th>
                  <th>{t("Min / available", "Tối thiểu / có sẵn")}</th>
                  <th>{t("Lead time / expiry", "Giao hàng / hết hạn")}</th>
                  <th className="numeric">{t("Net per pack", "Giá mỗi hộp")}</th>
                  <th className="numeric">{t("Tax", "Thuế")}</th>
                  <th className="numeric">{t("Total", "Tổng")}</th>
                  <th>{t("Decision", "Quyết định")}</th>
                </>
              }
              render={({ o, ok, total }) => (
                <tr key={o.id}>
                  <td>
                    <Link className="link" href={"/suppliers/" + o.supplier}>
                      {w.suppliers.find((s) => s.id === o.supplier)?.name}
                    </Link>
                    <div className="muted small">
                      {o.id} · v{o.version} · <Source offer={o} />
                    </div>
                    {best?.o === o && (
                      <Badge tone="success">{t("Lowest eligible total", "Tổng hợp lệ thấp nhất")}</Badge>
                    )}
                  </td>
                  <td>
                    {o.moq} / {o.available}
                  </td>
                  <td>
                    {o.days} {t("days", "ngày")}
                    <div className="muted small">{o.until}</div>
                  </td>
                  <td className="numeric">{money(o.price)}</td>
                  <td className="numeric">{total && ok ? money(total.tax) : "—"}</td>
                  <td className="numeric">
                    <strong>{total && ok ? money(total.total) : "—"}</strong>
                  </td>
                  <td>
                    {ok ? (
                      can("Buyer") ? (
                        <Button size="sm" variant="outline" asChild>
                          <Link href={"/purchase-orders/new?offer=" + o.id + "&qty=" + qty}>
                            {t("Draft PO", "Tạo đơn nháp")}
                            <ArrowRight />
                          </Link>
                        </Button>
                      ) : (
                        <Badge tone="success">{t("Eligible", "Phù hợp")}</Badge>
                      )
                    ) : (
                      <Badge tone="warning">{unavailable(w, o, t, qty)}</Badge>
                    )}
                  </td>
                </tr>
              )}
            />
          </>
        )}
      </section>
    </>
  )
}
