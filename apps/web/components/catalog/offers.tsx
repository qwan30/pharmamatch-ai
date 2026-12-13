import { useState } from "react"
import { useForm, useWatch } from "react-hook-form"
import Link from "next/link"
import { Plus, Scale } from "lucide-react"
import { Button, Modal, PageHeader, Status, Badge, Empty } from "@/components/ui"
import { formatVnd } from "@/lib/design/money"
import { useApp } from "@/lib/app"
import type { SKU, Supplier, Offer, OfferInput, Comparison } from "@/lib/core.generated"
import { Results, useDirectory, useList, useSave } from "./api"
import { Back, Grid, Identity, Packaging } from "./shared"
import { reason } from "./reasons"

type Directory = { products: Map<string, SKU>; suppliers: Map<string, Supplier> }
export function Offers({ compare }: { compare: boolean }) {
  const { w, t } = useApp()
  const write = w.permissions?.includes("offer.write")
  const [editing, edit] = useState<Offer | "new">()
  const [skuId, sku] = useState("")
  const [supplierId, supplier] = useState("")
  const catalog = useDirectory<SKU>("catalog/skus")
  const vendors = useDirectory<Supplier>("suppliers")
  const directory = {
    products: new Map(catalog.data?.map((s) => [s.id, s])),
    suppliers: new Map(vendors.data?.map((s) => [s.id, s])),
  }
  if (compare && !write) return <Empty title={t("Access restricted", "Không có quyền truy cập")} />
  return (
    <>
      {compare && <Back href="/offers">{t("Offers", "Báo giá")}</Back>}
      <PageHeader
        title={compare ? t("Compare offers", "So sánh báo giá") : t("Offers", "Báo giá")}
        subtitle={t(
          "Compare the same SKU and pack size across suppliers.",
          "Đối chiếu cùng SKU và quy cách giữa các nhà cung cấp.",
        )}
      >
        {!compare && write && (
          <>
            <Button asChild variant="outline">
              <Link href="/offers/compare">
                <Scale />
                {t("Compare offers", "So sánh báo giá")}
              </Link>
            </Button>
            <Button onClick={() => edit("new")}>
              <Plus />
              {t("New offer", "Tạo báo giá")}
            </Button>
          </>
        )}
      </PageHeader>
      <Results query={catalog}>
        <Results query={vendors}>
          {compare ? (
            <Compare {...directory} />
          ) : (
            <>
              <div className="fields">
                <label className="field">
                  SKU
                  <select value={skuId} onChange={(e) => sku(e.target.value)}>
                    <option value="">{t("All SKUs", "Tất cả SKU")}</option>
                    {catalog.data?.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.skuCode} · {s.brand}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  {t("Supplier", "Nhà cung cấp")}
                  <select value={supplierId} onChange={(e) => supplier(e.target.value)}>
                    <option value="">{t("All suppliers", "Tất cả nhà cung cấp")}</option>
                    {vendors.data?.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <OfferList
                key={skuId + supplierId}
                {...directory}
                filters={{ skuId, supplierId }}
                edit={write ? edit : undefined}
              />
              {editing && (
                <OfferForm
                  {...directory}
                  offer={editing === "new" ? undefined : editing}
                  close={() => edit(undefined)}
                />
              )}
            </>
          )}
        </Results>
      </Results>
    </>
  )
}
function OfferList({
  products,
  suppliers,
  filters,
  edit,
}: Directory & { filters: Record<string, string>; edit?: (item: Offer) => void }) {
  const { t, locale, date } = useApp()
  const offers = useList<Offer>("offers", filters)
  const unknown = t("Unknown", "Chưa rõ")
  return (
    <Results query={offers}>
      <Grid
        name={t("Offers", "Báo giá")}
        rows={offers.rows}
        identify={(o) => o.id}
        columns={[
          [
            t("Supplier", "Nhà cung cấp"),
            (o) => (
              <>
                <Link className="link" href={"/suppliers/" + o.supplierId}>
                  {suppliers.get(o.supplierId)?.name ?? o.supplierId}
                </Link>
                <div className="small muted">
                  {o.supplierSkuCode} · v{o.revision}
                </div>
              </>
            ),
          ],
          [
            "SKU",
            (o) => {
              const s = products.get(o.skuId)
              return s && s.revisionId === o.skuRevisionId ? (
                <Identity sku={s} />
              ) : (
                <>
                  <Link className="link" href={"/catalog/" + o.skuId}>
                    {s?.skuCode ?? o.skuId}
                  </Link>
                  <Status value="STALE" />
                  <div className="small">{o.skuRevisionId}</div>
                </>
              )
            },
          ],
          [
            t("Pack", "Quy cách"),
            (o) => (
              <>
                {o.orderUnit} · {o.baseUnitsPerOrderPack}
                <div className="small muted">{o.source}</div>
              </>
            ),
          ],
          [
            t("Net / pack", "Giá / gói"),
            (o) => (
              <>
                <strong>{formatVnd(o.priceVnd, locale)}</strong>
                <div className="small">
                  {t("Tax", "Thuế")} {o.taxBps} bps
                </div>
              </>
            ),
            "number",
          ],
          [
            t("MOQ / available", "Tối thiểu / có sẵn"),
            (o) => o.moq + " / " + (o.availablePacks ?? unknown),
            "number",
          ],
          [
            t("Validity", "Hiệu lực"),
            (o) => (
              <>
                {date(o.validFrom)} – {date(o.validTo)}
                <div className="small muted">
                  {o.leadDays} {t("days", "ngày")}
                </div>
              </>
            ),
          ],
          [
            t("Status", "Trạng thái"),
            (o) => (
              <div className="row">
                <Status value={o.status} />
                {edit && (
                  <Button size="sm" variant="outline" onClick={() => edit(o)}>
                    {t("Revise", "Chỉnh sửa")}
                  </Button>
                )}
              </div>
            ),
          ],
        ]}
      />
      {offers.pager}
    </Results>
  )
}
const amount = { inputMode: "numeric", pattern: "0|[1-9][0-9]{0,18}" } as const
const numeric = { type: "number", min: 0, max: 1000000 } as const
function OfferForm({ products, suppliers, offer, close }: Directory & { offer?: Offer; close: () => void }) {
  const { t, notify } = useApp()
  const { save, feedback, pending } = useSave()
  const { register, control, handleSubmit } = useForm<OfferInput>({
    defaultValues: {
      skuId: offer?.skuId ?? "",
      supplierId: offer?.supplierId ?? "",
      supplierSkuCode: offer?.supplierSkuCode ?? "",
      status: offer?.status ?? "ACTIVE",
      source: offer?.source ?? "",
      priceVnd: offer?.priceVnd,
      shippingVnd: offer?.shippingVnd,
      discountVnd: offer?.discountVnd ?? "0",
      validFrom: offer?.validFrom,
      validTo: offer?.validTo,
      taxBps: offer?.taxBps ?? 0,
      availablePacks: offer?.availablePacks,
      leadDays: offer?.leadDays ?? 0,
      moq: offer?.moq ?? 1,
    },
  })
  const sku = products.get(useWatch({ control, name: "skuId" }))
  const supplier = suppliers.get(useWatch({ control, name: "supplierId" }))
  const ready = sku?.status === "ACTIVE" && supplier?.status === "ACTIVE"
  return (
    <Modal
      open
      title={offer ? t("Revise offer", "Chỉnh sửa báo giá") : t("New offer", "Tạo báo giá")}
      onClose={() => !pending && close()}
      wide
    >
      <form
        className="stack"
        onSubmit={handleSubmit(async (data) => {
          if (!ready) return
          const body: OfferInput = {
            ...data,
            skuRevisionId: sku.revisionId,
            orderUnit: sku.pack.orderUnit,
            baseUnitsPerOrderPack: sku.pack.baseUnitsPerOrderPack,
            shippingVnd: data.shippingVnd || null,
            availablePacks: data.availablePacks ?? null,
          }
          const result = await save<Offer>(
            offer
              ? { method: "PATCH", path: "offers/" + offer.id, version: offer.version, body }
              : { path: "offers", body },
          )
          if (result) {
            close()
            notify(t("Offer saved", "Đã lưu báo giá"))
          }
        })}
      >
        <div className="fields">
          <label className="field">
            {t("Supplier", "Nhà cung cấp")}
            <select required disabled={!!offer} {...register("supplierId")}>
              <option value="">{t("Select supplier", "Chọn nhà cung cấp")}</option>
              {[...suppliers.values()]
                .filter((s) => s.status === "ACTIVE" || s.id === offer?.supplierId)
                .map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
            </select>
          </label>
          <label className="field">
            SKU
            <select required disabled={!!offer} {...register("skuId")}>
              <option value="">{t("Select SKU", "Chọn SKU")}</option>
              {[...products.values()]
                .filter((s) => s.status === "ACTIVE" || s.id === offer?.skuId)
                .map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.skuCode} · {s.brand}
                  </option>
                ))}
            </select>
          </label>
        </div>
        {sku && (
          <div className="master-summary between">
            <Identity sku={sku} />
            <Packaging sku={sku} />
          </div>
        )}
        {offer && sku?.revisionId !== offer.skuRevisionId && (
          <p className="notice warning">
            {t(
              "SKU revision changed. Check the new package before saving.",
              "Phiên bản SKU đã thay đổi. Kiểm tra quy cách mới trước khi lưu.",
            )}
          </p>
        )}
        <div className="master-group">
          <label className="field">
            {t("Supplier SKU code", "Mã SKU nhà cung cấp")}
            <input required readOnly={!!offer} maxLength={160} {...register("supplierSkuCode")} />
          </label>
          <label className="field">
            {t("Net VND per pack", "Giá mỗi gói (VND)")}
            <input required {...amount} {...register("priceVnd")} />
          </label>
          <label className="field">
            {t("Tax (bps)", "Thuế (bps)")}
            <input required {...numeric} max={10000} {...register("taxBps", { valueAsNumber: true })} />
          </label>
          <label className="field">
            {t("Discount (VND)", "Chiết khấu (VND)")}
            <input required {...amount} {...register("discountVnd")} />
          </label>
          <label className="field">
            {t("Shipping (VND)", "Vận chuyển (VND)")}
            <input placeholder={t("Unknown", "Chưa rõ")} {...amount} {...register("shippingVnd")} />
          </label>
          <label className="field">
            {t("Minimum packs", "Số gói tối thiểu")}
            <input required {...numeric} min={1} {...register("moq", { valueAsNumber: true })} />
          </label>
          <label className="field">
            {t("Available packs", "Số gói có sẵn")}
            <input
              {...numeric}
              placeholder={t("Unknown", "Chưa rõ")}
              {...register("availablePacks", {
                setValueAs: (v) => (v === "" || v == null ? null : Number(v)),
              })}
            />
          </label>
          <label className="field">
            {t("Lead time (days)", "Giao hàng (ngày)")}
            <input {...numeric} required {...register("leadDays", { valueAsNumber: true })} />
          </label>
          <label className="field">
            {t("Valid from", "Từ ngày")}
            <input required type="date" {...register("validFrom")} />
          </label>
          <label className="field">
            {t("Valid to", "Đến ngày")}
            <input required type="date" {...register("validTo")} />
          </label>
          <label className="field">
            {t("Source", "Nguồn")}
            <input required maxLength={160} {...register("source")} />
          </label>
          <label className="field">
            {t("Status", "Trạng thái")}
            <select {...register("status")}>
              <option value="ACTIVE">{t("Active", "Hoạt động")}</option>
              <option value="INACTIVE">{t("Inactive", "Ngừng hoạt động")}</option>
            </select>
          </label>
        </div>
        {feedback}
        <div className="actions">
          <Button type="submit" disabled={pending || !ready}>
            {t("Save offer", "Lưu báo giá")}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
function Compare({ products, suppliers }: Directory) {
  const { t, w, date, locale } = useApp()
  const { save, pending, feedback } = useSave()
  const [result, set] = useState<Comparison>()
  const unknown = t("Unknown", "Chưa rõ")
  const money = (value: string | null) => (value === null ? unknown : formatVnd(value, locale))
  const sku = result && products.get(result.skuId)
  return (
    <>
      <form
        className="master-group"
        onChange={() => set(undefined)}
        onSubmit={async (e) => {
          e.preventDefault()
          const data = new FormData(e.currentTarget)
          const body = {
            skuId: data.get("skuId"),
            warehouseId: data.get("warehouseId"),
            qtyPacks: Number(data.get("qtyPacks")),
          }
          set(undefined)
          set(await save<Comparison>({ path: "offers/compare", body }))
        }}
      >
        <label className="field">
          SKU
          <select name="skuId" required disabled={pending}>
            <option value="">{t("Select SKU", "Chọn SKU")}</option>
            {[...products.values()]
              .filter((s) => s.status === "ACTIVE")
              .map((s) => (
                <option key={s.id} value={s.id}>
                  {s.skuCode} · {s.brand}
                </option>
              ))}
          </select>
        </label>
        <label className="field">
          {t("Warehouse", "Kho")}
          <select name="warehouseId" required disabled={pending}>
            {w.warehouses
              .filter((h) => h.active)
              .map((h) => (
                <option key={h.id} value={h.id}>
                  {h.name}
                </option>
              ))}
          </select>
        </label>
        <label className="field">
          {t("Requested packs", "Số gói cần mua")}
          <input
            required
            name="qtyPacks"
            type="number"
            min={1}
            max={1000000}
            defaultValue={1}
            disabled={pending}
          />
        </label>
        <Button type="submit" disabled={pending}>
          {t("Compare", "So sánh")}
        </Button>
      </form>
      {feedback}
      {result && (
        <>
          <div className="master-summary between">
            {sku && (
              <>
                <Identity sku={sku} />
                <Packaging sku={sku} />
              </>
            )}
            <span>
              {result.qtyPacks} {t("packs", "gói")} · {date(result.asOf)}
            </span>
          </div>
          <Grid
            name={t("Offer comparison", "So sánh báo giá")}
            rows={result.offers}
            identify={(o) => o.offerId}
            columns={[
              [
                t("Supplier", "Nhà cung cấp"),
                (o) => (
                  <>
                    {suppliers.get(o.supplierId)?.name ?? o.supplierId}
                    <details>
                      <summary>{t("Revision", "Phiên bản")}</summary>
                      <span className="master-source">{o.revisionId}</span>
                    </details>
                  </>
                ),
              ],
              [t("Price / pack", "Giá / gói"), (o) => money(o.priceVnd), "number"],
              [t("Net", "Giá ròng"), (o) => money(o.netVnd), "number"],
              [t("Tax", "Thuế"), (o) => money(o.taxVnd), "number"],
              [t("Shipping", "Vận chuyển"), (o) => money(o.shippingVnd), "number"],
              [t("Total", "Tổng"), (o) => <strong>{money(o.totalVnd)}</strong>, "number"],
              [t("Available", "Có sẵn"), (o) => o.availablePacks ?? unknown, "number"],
              [
                t("Valid to", "Đến ngày"),
                (o) => (
                  <>
                    {date(o.validTo)}
                    <div>
                      {o.leadDays} {t("days", "ngày")}
                    </div>
                  </>
                ),
              ],
              [
                t("Eligibility", "Điều kiện"),
                (o) => (
                  <>
                    <Badge tone={o.eligible ? "success" : "danger"}>
                      {o.eligible ? t("Eligible", "Đủ điều kiện") : t("Ineligible", "Không đủ điều kiện")}
                    </Badge>
                    {o.reason && (
                      <div className="small">
                        {reason(o.reason, t)} <span className="muted">{o.reason}</span>
                      </div>
                    )}
                    {o.requiresConfirmation && (
                      <Badge tone="warning">{t("Confirmation needed", "Cần xác nhận")}</Badge>
                    )}
                  </>
                ),
              ],
            ]}
          />
          {result.feasible ? (
            <>
              <h2>{t("Suggested allocation", "Phân bổ đề xuất")}</h2>
              <Grid
                name={t("Suggested allocation", "Phân bổ đề xuất")}
                rows={result.allocations}
                identify={(a) => a.offerId}
                columns={[
                  [
                    t("Supplier", "Nhà cung cấp"),
                    (a) => {
                      const offer = result.offers.find((o) => o.offerId === a.offerId)
                      return offer && suppliers.get(offer.supplierId)?.name
                    },
                  ],
                  [t("Packs", "Số gói"), (a) => a.qtyPacks, "number"],
                  [t("Total", "Tổng"), (a) => money(a.totalVnd), "number"],
                ]}
              />
            </>
          ) : (
            <p role="status" className="notice warning">
              {t(
                "No allocation meets the requested quantity.",
                "Không có phương án đáp ứng số lượng đã yêu cầu.",
              )}
            </p>
          )}
        </>
      )}
    </>
  )
}
