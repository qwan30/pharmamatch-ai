import { useState } from "react"
import { useFieldArray, useForm, useWatch } from "react-hook-form"
import { Plus, Trash2, BookOpen } from "lucide-react"
import { useApp } from "@/lib/app"
import type { SKU, SKUInput, Taxon } from "@/lib/core.generated"
import { Button, Modal, PageHeader, Tabs } from "@/components/ui"
import { Results, useDirectory, useSave } from "./api"
import { Back, Grid } from "./shared"

export function Taxonomy() {
  const { t } = useApp()
  const [open, show] = useState(false)
  const [tab, setTab] = useState("ingredients")
  return (
    <>
      <Button size="sm" variant="outline" onClick={() => show(true)}>
        <BookOpen />
        {t("Ingredients & manufacturers", "Hoạt chất & nhà sản xuất")}
      </Button>
      <Modal open={open} onClose={() => show(false)} title={t("Reference data", "Dữ liệu chuẩn")} wide>
        <div className="stack">
          <Tabs
            items={[
              { value: "ingredients", label: t("Ingredients", "Hoạt chất") },
              { value: "manufacturers", label: t("Manufacturers", "Nhà sản xuất") },
            ]}
            value={tab}
            onChange={setTab}
          />
          <Taxa key={tab} tab={tab} />
        </div>
      </Modal>
    </>
  )
}
function Taxa({ tab }: { tab: string }) {
  const { t, notify } = useApp()
  const path = "catalog/" + tab
  const list = useDirectory<Taxon>(path)
  const { pending, save, feedback } = useSave()
  return (
    <>
      <form
        className="stack"
        onSubmit={async (event) => {
          event.preventDefault()
          const form = event.currentTarget
          const data = new FormData(form)
          const aliases = String(data.get("aliases"))
            .split(",")
            .map((a) => a.trim())
            .filter(Boolean)
          const created = await save<Taxon>({
            path,
            body: {
              code: data.get("code"),
              name: data.get("name"),
              country: data.get("country") || undefined,
              aliases,
            },
          })
          if (created) {
            form.reset()
            notify(t("Reference added", "Đã thêm dữ liệu chuẩn"))
          }
        }}
      >
        <div className="master-group">
          <label className="field">
            {t("Code", "Mã")}
            <input name="code" required maxLength={80} />
          </label>
          <label className="field">
            {t("Canonical name", "Tên chuẩn")}
            <input name="name" required maxLength={160} />
          </label>
          {tab === "manufacturers" && (
            <label className="field">
              {t("Country", "Quốc gia")}
              <input name="country" maxLength={160} />
            </label>
          )}
          <label className="field">
            {t("Aliases, separated by commas", "Tên khác, cách bằng dấu phẩy")}
            <input name="aliases" />
          </label>
        </div>
        {feedback}
        <div className="actions">
          <Button type="submit" disabled={pending}>
            <Plus />
            {tab === "manufacturers"
              ? t("Add manufacturer", "Thêm nhà sản xuất")
              : t("Add ingredient", "Thêm hoạt chất")}
          </Button>
        </div>
      </form>
      <Results query={list}>
        <Grid
          name={t("Reference data", "Dữ liệu chuẩn")}
          identify={(taxon) => taxon.id}
          rows={list.data ?? []}
          columns={[
            [t("Code", "Mã"), (taxon) => taxon.code],
            [
              t("Name", "Tên"),
              (taxon) => (
                <>
                  {taxon.name} {taxon.country}
                </>
              ),
            ],
            [t("Aliases", "Tên khác"), (taxon) => taxon.aliases?.join(", ") || "—"],
          ]}
        />
      </Results>
    </>
  )
}
const component = { ingredientCode: "", amount: "", unit: "", denominatorAmount: "1", denominatorUnit: "" }
const level = { unit: "", count: 1, child: "" }
const decimal = { inputMode: "decimal", required: true, pattern: "[0-9]{1,12}([.][0-9]{1,8})?" } as const
const count = { type: "number", min: 1, max: 1000000000, required: true } as const
function initial(sku?: SKU): SKUInput {
  return {
    skuCode: sku?.skuCode ?? "",
    brand: sku?.brand ?? "",
    genericName: sku?.genericName ?? "",
    familyCode: sku?.familyCode ?? "",
    manufacturerCode: sku?.manufacturerCode ?? "",
    dosageForm: sku?.dosageForm ?? "",
    route: sku?.route ?? "",
    releaseType: sku?.releaseType ?? "",
    provenance: sku?.provenance ?? "",
    status: sku?.status ?? "ACTIVE",
    components: sku?.components ?? [component],
    pack: sku?.pack ?? { orderUnit: "", baseUnit: "", baseUnitsPerOrderPack: 1, levels: [level] },
    identifiers: sku?.identifiers ?? [],
  }
}
export function ProductForm({ product, cancel }: { product?: SKU; cancel?: () => void }) {
  const { t, go, notify } = useApp()
  const { save, pending, feedback } = useSave()
  const ingredients = useDirectory<Taxon>("catalog/ingredients")
  const manufacturers = useDirectory<Taxon>("catalog/manufacturers")
  const { control, register, handleSubmit } = useForm<SKUInput>({ defaultValues: initial(product) })
  const parts = useFieldArray({ name: "components", control })
  const levels = useFieldArray({ name: "pack.levels", control })
  const ids = useFieldArray({ name: "identifiers", control })
  const active = useWatch({ control, name: "status" }) === "ACTIVE"
  const title = product ? t("Edit SKU", "Sửa SKU") : t("New SKU", "Tạo SKU")
  return (
    <>
      <Back href="/catalog">{t("Products & SKUs", "Sản phẩm & SKU")}</Back>
      <PageHeader
        title={title}
        subtitle={
          product
            ? product.skuCode + " · " + t("Changes create a new revision.", "Thay đổi sẽ tạo phiên bản mới.")
            : t(
                "Record the exact product and its commercial package.",
                "Ghi đúng thông tin sản phẩm và quy cách thương mại.",
              )
        }
      >
        <Taxonomy />
      </PageHeader>
      <Results query={ingredients}>
        <Results query={manufacturers}>
          <form
            className="master-form stack"
            onSubmit={handleSubmit(async (body) => {
              const result = await save<SKU>(
                product
                  ? { method: "PATCH", path: "catalog/skus/" + product.id, version: product.version, body }
                  : { path: "catalog/skus", body },
              )
              if (result) {
                notify(t("SKU saved", "Đã lưu SKU"))
                if (cancel) cancel()
                else go("/catalog/" + result.id)
              }
            })}
          >
            <section className="master-section stack">
              <h2>{t("Product identity", "Định danh sản phẩm")}</h2>
              <div className="master-group">
                <label className="field">
                  {t("SKU code", "Mã SKU")}
                  <input {...register("skuCode")} readOnly={!!product} required maxLength={80} />
                </label>
                <label className="field">
                  {t("Brand", "Tên thương mại")}
                  <input {...register("brand")} required maxLength={160} />
                </label>
                <label className="field">
                  {t("Generic name", "Tên gốc")}
                  <input {...register("genericName")} maxLength={160} />
                </label>
                <label className="field">
                  {t("Family code", "Mã nhóm")}
                  <input {...register("familyCode")} maxLength={80} />
                </label>
                <label className="field">
                  {t("Status", "Trạng thái")}
                  <select {...register("status")}>
                    <option value="ACTIVE">{t("Active", "Hoạt động")}</option>
                    <option value="DRAFT">{t("Draft", "Nháp")}</option>
                  </select>
                </label>
              </div>
              <div className="master-group">
                <label className="field">
                  {t("Manufacturer", "Nhà sản xuất")}
                  <select {...register("manufacturerCode")} required={active}>
                    <option value="">{t("Choose manufacturer", "Chọn nhà sản xuất")}</option>
                    {manufacturers.data?.map((m) => (
                      <option key={m.id} value={m.code}>
                        {m.code} · {m.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  {t("Dosage form", "Dạng bào chế")}
                  <input required={active} {...register("dosageForm")} placeholder="TABLET" maxLength={160} />
                </label>
                <label className="field">
                  {t("Route", "Đường dùng")}
                  <input required={active} {...register("route")} placeholder="ORAL" maxLength={160} />
                </label>
                <label className="field">
                  {t("Release type", "Kiểu giải phóng")}
                  <input
                    required={active}
                    {...register("releaseType")}
                    placeholder="IMMEDIATE"
                    maxLength={160}
                  />
                </label>
                <label className="field">
                  {t("Source", "Nguồn")}
                  <input required {...register("provenance")} maxLength={160} />
                </label>
              </div>
              {!active && (
                <p className="notice warning">
                  {t(
                    "Drafts are unavailable for matching or ordering.",
                    "Bản nháp chưa thể dùng để đối sánh hoặc đặt hàng.",
                  )}
                </p>
              )}
            </section>
            <section className="master-section stack">
              <div className="between">
                <h2>{t("Ingredients & strengths", "Hoạt chất & hàm lượng")}</h2>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={parts.fields.length >= 32}
                  onClick={() => parts.append(component)}
                >
                  <Plus />
                  {t("Add component", "Thêm thành phần")}
                </Button>
              </div>
              {parts.fields.map((field, i) => (
                <fieldset className="master-parts" key={field.id}>
                  <legend className="sr-only">
                    {t("Component", "Thành phần")} {i + 1}
                  </legend>
                  <label className="field">
                    {t("Ingredient", "Hoạt chất")}
                    <select required {...register(`components.${i}.ingredientCode`)}>
                      <option value="">{t("Choose ingredient", "Chọn hoạt chất")}</option>
                      {ingredients.data?.map((m) => (
                        <option key={m.id} value={m.code}>
                          {m.code} · {m.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="field">
                    {t("Strength", "Hàm lượng")}
                    <input {...decimal} {...register(`components.${i}.amount`)} />
                  </label>
                  <label className="field">
                    {t("Unit", "Đơn vị")}
                    <input required {...register(`components.${i}.unit`)} placeholder="mg" />
                  </label>
                  <label className="field">
                    {t("Per", "Trên")}
                    <input {...decimal} {...register(`components.${i}.denominatorAmount`)} />
                  </label>
                  <label className="field">
                    {t("Base unit", "Đơn vị cơ sở")}
                    <input required {...register(`components.${i}.denominatorUnit`)} placeholder="TABLET" />
                  </label>
                  <Button
                    size="icon"
                    variant="ghost"
                    aria-label={t("Remove component", "Xóa thành phần") + " " + (i + 1)}
                    disabled={active && parts.fields.length === 1}
                    onClick={() => parts.remove(i)}
                  >
                    <Trash2 />
                  </Button>
                </fieldset>
              ))}
            </section>
            <section className="master-section stack">
              <div className="between">
                <h2>{t("Packaging", "Quy cách đóng gói")}</h2>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={levels.fields.length >= 12}
                  onClick={() => levels.append(level)}
                >
                  <Plus />
                  {t("Add level", "Thêm cấp")}
                </Button>
              </div>
              <div className="master-group">
                <label className="field">
                  {t("Order unit", "Đơn vị đặt hàng")}
                  <input required {...register("pack.orderUnit")} placeholder="BOX" />
                </label>
                <label className="field">
                  {t("Base unit", "Đơn vị cơ sở")}
                  <input required {...register("pack.baseUnit")} placeholder="TABLET" />
                </label>
                <label className="field">
                  {t("Base units per order pack", "Đơn vị cơ sở mỗi gói")}
                  <input {...count} {...register("pack.baseUnitsPerOrderPack", { valueAsNumber: true })} />
                </label>
              </div>
              <p className="muted small">
                {t(
                  "Start with the order unit. Each level contains the next unit, ending at the base unit.",
                  "Bắt đầu từ đơn vị đặt hàng. Mỗi cấp chứa đơn vị tiếp theo, kết thúc bằng đơn vị cơ sở.",
                )}
              </p>
              {levels.fields.map((field, i) => (
                <fieldset className="master-group" key={field.id}>
                  <legend className="sr-only">
                    {t("Level", "Cấp")} {i + 1}
                  </legend>
                  <label className="field">
                    {t("Package unit", "Đơn vị bao gói")}
                    <input required {...register(`pack.levels.${i}.unit`)} />
                  </label>
                  <label className="field">
                    {t("Count", "Số lượng")}
                    <input {...count} {...register(`pack.levels.${i}.count`, { valueAsNumber: true })} />
                  </label>
                  <label className="field">
                    {t("Child unit", "Đơn vị con")}
                    <input required {...register(`pack.levels.${i}.child`)} />
                  </label>
                  <Button
                    size="icon"
                    variant="ghost"
                    aria-label={t("Remove level", "Xóa cấp") + " " + (i + 1)}
                    onClick={() => levels.remove(i)}
                  >
                    <Trash2 />
                  </Button>
                </fieldset>
              ))}
            </section>
            <section className="master-section stack">
              <div className="between">
                <h2>{t("Identifiers", "Mã định danh")}</h2>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={ids.fields.length >= 32}
                  onClick={() => ids.append({ kind: "GTIN", value: "", verified: false })}
                >
                  <Plus />
                  {t("Add identifier", "Thêm mã định danh")}
                </Button>
              </div>
              {ids.fields.map((field, i) => (
                <div className="master-group" key={field.id}>
                  <label className="field">
                    {t("Kind", "Loại")}
                    <input required {...register(`identifiers.${i}.kind`)} />
                  </label>
                  <label className="field">
                    {t("Value", "Giá trị")}
                    <input required {...register(`identifiers.${i}.value`)} />
                  </label>
                  <label className="row">
                    <input type="checkbox" {...register(`identifiers.${i}.verified`)} />
                    {t("Verified", "Đã xác minh")}
                  </label>
                  <Button
                    size="icon"
                    variant="ghost"
                    aria-label={t("Remove identifier", "Xóa mã định danh") + " " + (i + 1)}
                    onClick={() => ids.remove(i)}
                  >
                    <Trash2 />
                  </Button>
                </div>
              ))}
            </section>
            {feedback}
            <div className="actions">
              <Button
                variant="outline"
                disabled={pending}
                onClick={() => (cancel ? cancel() : go("/catalog"))}
              >
                {t("Cancel", "Hủy")}
              </Button>
              <Button type="submit" disabled={pending}>
                {product ? t("Save revision", "Lưu phiên bản") : t("Create SKU", "Tạo SKU")}
              </Button>
            </div>
          </form>
        </Results>
      </Results>
    </>
  )
}
