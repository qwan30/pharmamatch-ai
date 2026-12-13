import { useState } from "react"
import Link from "next/link"
import { Plus } from "lucide-react"
import { useForm } from "react-hook-form"
import { useApp } from "@/lib/app"
import type { Mapping, SKU, Supplier, SupplierInput } from "@/lib/core.generated"
import { Button, Modal, PageHeader, Status } from "@/components/ui"
import { Results, useResource, useDirectory, useList, useSave } from "./api"
import { Back, Confirm, Grid, Identity } from "./shared"

function Warehouses({ supplier }: { supplier: Supplier }) {
  const { w, t } = useApp()
  return supplier.warehouseIds?.length
    ? supplier.warehouseIds.map((id) => w.warehouses.find((x) => x.id === id)?.name ?? id).join(", ")
    : t("All warehouses", "Tất cả kho")
}
export function Suppliers() {
  const { t, w } = useApp()
  const query = useList<Supplier>("suppliers")
  const [open, show] = useState(false)
  return (
    <>
      <PageHeader
        title={t("Suppliers", "Nhà cung cấp")}
        subtitle={t(
          "Manage supplier profiles, delivery times and product codes.",
          "Quản lý hồ sơ, thời gian giao hàng và mã sản phẩm.",
        )}
      >
        {w.permissions?.includes("supplier.write") && (
          <Button onClick={() => show(true)}>
            <Plus />
            {t("New supplier", "Thêm nhà cung cấp")}
          </Button>
        )}
      </PageHeader>
      <Results query={query}>
        <Grid
          name={t("Suppliers", "Nhà cung cấp")}
          rows={query.rows}
          identify={(s) => s.id}
          columns={[
            [
              t("Supplier", "Nhà cung cấp"),
              (s) => (
                <>
                  <Link className="link" href={"/suppliers/" + s.id}>
                    {s.name}
                  </Link>
                  <div className="small muted">{s.code}</div>
                </>
              ),
            ],
            [t("Contact", "Liên hệ"), (s) => s.contact || "—"],
            [t("Lead time (days)", "Giao hàng (ngày)"), (s) => s.leadDays, "number"],
            [t("Warehouse access", "Kho áp dụng"), (s) => <Warehouses supplier={s} />],
            [t("Status", "Trạng thái"), (s) => <Status value={s.status} />],
          ]}
        />
        {query.pager}
      </Results>
      {open && <SupplierForm close={() => show(false)} />}
    </>
  )
}
function SupplierForm({ supplier, close }: { supplier?: Supplier; close: () => void }) {
  const { w, t, go, notify } = useApp()
  const { save, pending, feedback } = useSave()
  const { register, handleSubmit } = useForm<SupplierInput>({
    defaultValues: {
      name: supplier?.name,
      code: supplier?.code,
      contact: supplier?.contact,
      externalRef: supplier?.externalRef,
      notes: supplier?.notes,
      leadDays: supplier?.leadDays ?? 0,
      status: supplier?.status ?? "ACTIVE",
    },
  })
  const [ids, set] = useState(supplier?.warehouseIds ?? [])
  return (
    <Modal
      open
      title={supplier ? t("Edit supplier", "Sửa nhà cung cấp") : t("New supplier", "Thêm nhà cung cấp")}
      onClose={() => !pending && close()}
      wide
    >
      <form
        className="stack"
        onSubmit={handleSubmit(async (fields) => {
          const body = { ...fields, warehouseIds: ids }
          const result = await save<Supplier>(
            supplier
              ? { path: "suppliers/" + supplier.id, method: "PATCH", version: supplier.version, body }
              : { path: "suppliers", body },
          )
          if (result) {
            close()
            notify(t("Supplier saved", "Đã lưu nhà cung cấp"))
            if (!supplier) go("/suppliers/" + result.id)
          }
        })}
      >
        <div className="fields">
          <label className="field">
            {t("Supplier code", "Mã nhà cung cấp")}
            <input required maxLength={160} {...register("code")} />
          </label>
          <label className="field">
            {t("Name", "Tên")}
            <input required maxLength={160} {...register("name")} />
          </label>
          <label className="field">
            {t("Contact", "Liên hệ")}
            <input maxLength={160} {...register("contact")} />
          </label>
          <label className="field">
            {t("External reference", "Mã tham chiếu")}
            <input maxLength={160} {...register("externalRef")} />
          </label>
          <label className="field">
            {t("Lead time (days)", "Giao hàng (ngày)")}
            <input type="number" required min={0} {...register("leadDays", { valueAsNumber: true })} />
          </label>
          <label className="field">
            {t("Status", "Trạng thái")}
            <select {...register("status")}>
              <option value="ACTIVE">{t("Active", "Hoạt động")}</option>
              <option value="INACTIVE">{t("Inactive", "Ngừng hoạt động")}</option>
            </select>
          </label>
        </div>
        <fieldset className="stack">
          <legend>
            {t("Allowed warehouses · leave empty for all", "Kho áp dụng · bỏ trống để chọn tất cả")}
          </legend>
          <div className="row">
            {w.warehouses
              .filter((h) => h.active || ids.includes(h.id))
              .map((h) => (
                <label key={h.id} className="row">
                  <input
                    type="checkbox"
                    checked={ids.includes(h.id)}
                    onChange={(e) => set(e.target.checked ? [...ids, h.id] : ids.filter((id) => id !== h.id))}
                  />
                  {h.name}
                </label>
              ))}
          </div>
        </fieldset>
        <label className="field">
          {t("Notes", "Ghi chú")}
          <textarea {...register("notes")} />
        </label>
        {feedback}
        <div className="actions">
          <Button type="submit" disabled={pending}>
            {t("Save supplier", "Lưu nhà cung cấp")}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
export function SupplierDetail({ id }: { id: string }) {
  const { t, w } = useApp()
  const query = useResource<Supplier>("suppliers/" + id)
  const supplier = query.data?.data
  const [editing, edit] = useState<Supplier>()
  const [archive, show] = useState<Supplier>()
  const { pending, save, feedback } = useSave()
  return (
    <>
      <Back href="/suppliers">{t("Suppliers", "Nhà cung cấp")}</Back>
      <Results query={query}>
        {supplier && (
          <>
            <PageHeader
              title={supplier.name}
              subtitle={
                <>
                  {supplier.code} · VND · <Status value={supplier.status} />
                </>
              }
            >
              {supplier.status !== "ARCHIVED" && w.permissions?.includes("supplier.write") && (
                <>
                  <Button variant="danger" onClick={() => show(supplier)}>
                    {t("Archive supplier", "Lưu trữ nhà cung cấp")}
                  </Button>
                  <Button onClick={() => edit(supplier)}>{t("Edit supplier", "Sửa nhà cung cấp")}</Button>
                </>
              )}
            </PageHeader>
            <dl className="master-details panel">
              <div>
                <dt>{t("Lead time (days)", "Giao hàng (ngày)")}</dt>
                <dd>{supplier.leadDays}</dd>
              </div>
              <div>
                <dt>{t("Contact", "Liên hệ")}</dt>
                <dd>{supplier.contact || "—"}</dd>
              </div>
              <div>
                <dt>{t("External reference", "Mã tham chiếu")}</dt>
                <dd>{supplier.externalRef || "—"}</dd>
              </div>
              <div>
                <dt>{t("Warehouse access", "Kho áp dụng")}</dt>
                <dd>
                  <Warehouses supplier={supplier} />
                </dd>
              </div>
              <div>
                <dt>{t("Notes", "Ghi chú")}</dt>
                <dd>{supplier.notes || "—"}</dd>
              </div>
            </dl>
            <Mappings supplier={supplier} />
            {editing && <SupplierForm supplier={editing} close={() => edit(undefined)} />}
            {archive && (
              <Modal
                open
                title={t("Archive supplier", "Lưu trữ nhà cung cấp")}
                onClose={() => !pending && show(undefined)}
              >
                <div className="stack">
                  <strong>
                    {archive.name} · v{archive.version}
                  </strong>
                  <p>
                    {t(
                      "This supplier will be unavailable for new offers and orders. Historical records are kept.",
                      "Nhà cung cấp này sẽ không nhận báo giá và đơn hàng mới. Dữ liệu lịch sử vẫn được giữ.",
                    )}
                  </p>
                  {feedback}
                  <div className="actions">
                    <Button
                      variant="destructive"
                      disabled={pending}
                      onClick={async () => {
                        const { name, code, leadDays, warehouseIds, notes, contact, externalRef } = archive
                        const result = await save<Supplier>({
                          path: "suppliers/" + id,
                          version: archive.version,
                          method: "PATCH",
                          body: {
                            name,
                            code,
                            status: "ARCHIVED",
                            leadDays,
                            warehouseIds,
                            notes,
                            contact,
                            externalRef,
                          },
                        })
                        if (result) show(undefined)
                      }}
                    >
                      {t("Confirm archive", "Xác nhận lưu trữ")}
                    </Button>
                  </div>
                </div>
              </Modal>
            )}
          </>
        )}
      </Results>
    </>
  )
}

function Mappings({ supplier }: { supplier: Supplier }) {
  const { t, w, actor, notify } = useApp()
  const path = "suppliers/" + supplier.id + "/mappings"
  const mappings = useList<Mapping>(path)
  const skus = useDirectory<SKU>("catalog/skus")
  const { pending, save, feedback } = useSave()
  const products = new Map(skus.data?.map((s) => [s.id, s]))
  const active = supplier.status === "ACTIVE"
  return (
    <section className="stack">
      <h2>{t("Supplier SKU mappings", "Đối chiếu mã SKU nhà cung cấp")}</h2>
      <Results query={skus}>
        {active && w.permissions?.includes("supplier.write") && (
          <form
            className="master-group"
            onSubmit={async (e) => {
              e.preventDefault()
              const form = e.currentTarget
              const data = new FormData(form)
              const sku = products.get(String(data.get("skuId")))
              if (!sku) return
              const result = await save({
                path,
                body: {
                  skuId: sku.id,
                  skuRevisionId: sku.revisionId,
                  source: data.get("source"),
                  supplierSkuCode: data.get("supplierSkuCode"),
                },
              })
              if (result) {
                form.reset()
                notify(t("Mapping proposed", "Đã đề xuất liên kết"))
              }
            }}
          >
            <label className="field">
              {t("Supplier SKU code", "Mã SKU nhà cung cấp")}
              <input name="supplierSkuCode" maxLength={160} required />
            </label>
            <label className="field">
              SKU
              <select name="skuId" required>
                <option value="">{t("Select SKU", "Chọn SKU")}</option>
                {skus.data
                  ?.filter((s) => s.status === "ACTIVE")
                  .map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.skuCode} · {s.brand} · v{s.revision}
                    </option>
                  ))}
              </select>
            </label>
            <label className="field">
              {t("Source", "Nguồn")}
              <input name="source" required maxLength={160} />
            </label>
            <Button type="submit" disabled={pending}>
              {t("Propose mapping", "Đề xuất liên kết")}
            </Button>
          </form>
        )}
        {feedback}
        <Results query={mappings}>
          <Grid
            name={t("SKU mappings", "Liên kết SKU")}
            rows={mappings.rows}
            identify={(m) => m.id}
            columns={[
              [t("Supplier SKU code", "Mã SKU nhà cung cấp"), (m) => m.supplierSkuCode],
              [
                "SKU",
                (m) => {
                  const sku = products.get(m.skuId)
                  return sku ? <Identity sku={sku} /> : m.skuId
                },
              ],
              [t("Source", "Nguồn"), (m) => m.source],
              [t("Status", "Trạng thái"), (m) => <Status value={m.status} />],
              [
                t("Review", "Xem xét"),
                (m) =>
                  active &&
                  m.status === "PROPOSED" &&
                  (m.proposedBy === actor.id ? (
                    <small>{t("Requires another reviewer", "Cần người khác duyệt")}</small>
                  ) : (
                    w.permissions?.includes("alias.approve") && (
                      <Confirm
                        reason
                        target={m.supplierSkuCode}
                        path={path + "/" + m.id + "/verify"}
                        version={m.version}
                        label={t("Verify mapping", "Xác minh liên kết")}
                        description={
                          supplier.name +
                          " · " +
                          (products.get(m.skuId)?.skuCode ?? m.skuId) +
                          " · " +
                          m.source
                        }
                      />
                    )
                  )),
              ],
            ]}
          />
          {mappings.pager}
        </Results>
      </Results>
    </section>
  )
}
