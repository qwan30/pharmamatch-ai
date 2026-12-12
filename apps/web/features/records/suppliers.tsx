import { useState } from "react"
import Link from "next/link"
import { Pencil, Plus } from "lucide-react"
import { Button, PageHeader, Modal, Search, Status, Tabs } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { Supplier } from "@/lib/model"
import { matches } from "./format"
import { Back, Table } from "./shared"
import { Mappings } from "./catalog"
import { OfferList } from "./offers"

function SupplierForm({ supplier, onClose }: { supplier?: Supplier; onClose: () => void }) {
  const { t, act, pending, go } = useApp()
  const [active, setActive] = useState(supplier?.active ?? true)
  return (
    <Modal
      open
      onClose={onClose}
      title={supplier ? t("Edit supplier", "Sửa nhà cung cấp") : t("New supplier", "Thêm nhà cung cấp")}
    >
      <form
        className="stack"
        onSubmit={async (e) => {
          e.preventDefault()
          const data = Object.fromEntries(new FormData(e.currentTarget))
          const result = await act(supplier ? "records.updateSupplier" : "records.createSupplier", {
            ...data,
            id: supplier?.id,
            active,
          })
          if (result) {
            onClose()
            if (result.href) go(result.href)
          }
        }}
      >
        <label className="field">
          {t("Supplier name", "Tên nhà cung cấp")}
          <input name="name" maxLength={160} defaultValue={supplier?.name} required />
        </label>
        <label className="field">
          {t("Email address", "Địa chỉ email")}
          <input name="email" type="email" maxLength={254} defaultValue={supplier?.email} required />
        </label>
        <label className="field">
          {t("City", "Thành phố")}
          <input name="city" maxLength={160} defaultValue={supplier?.city} required />
        </label>
        {supplier && (
          <label className="row">
            <input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} />
            {t("Active supplier", "Nhà cung cấp đang hoạt động")}
          </label>
        )}
        {!active && (
          <p className="notice warning">
            {t(
              "Deactivation prevents new offers and purchase orders. Order history is retained.",
              "Ngừng hoạt động sẽ chặn báo giá và đơn mua mới. Lịch sử đơn hàng vẫn được giữ.",
            )}
          </p>
        )}
        <div className="actions">
          <Button variant="outline" onClick={onClose}>
            {t("Cancel", "Hủy")}
          </Button>
          <Button type="submit" disabled={pending}>
            {t("Save supplier", "Lưu nhà cung cấp")}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
export function Suppliers() {
  const { w, t, can } = useApp()
  const [add, setAdd] = useState(false)
  const [search, setSearch] = useState("")
  const [filter, setFilter] = useState("")
  const rows = w.suppliers.filter(
    (s) => matches(search, s.id, s.name, s.email, s.city) && (!filter || (s.active ? "active" : "inactive") === filter),
  )
  return (
    <>
      <PageHeader
        title={t("Suppliers", "Nhà cung cấp")}
        subtitle={t(
          "View supplier contacts, offers and verified identifiers.",
          "Xem liên hệ, báo giá và mã đã xác minh của nhà cung cấp.",
        )}
      >
        {can("Admin", "Buyer") && (
          <Button onClick={() => setAdd(true)}>
            <Plus />
            {t("New supplier", "Thêm nhà cung cấp")}
          </Button>
        )}
      </PageHeader>
      <div className="panel stack">
        <div className="between">
          <Tabs
            items={[
              { value: "", label: t("All", "Tất cả"), count: w.suppliers.length },
              { value: "active", label: t("Active", "Đang hoạt động") },
              { value: "inactive", label: t("Inactive", "Ngừng hoạt động") },
            ]}
            value={filter}
            onChange={setFilter}
          />
          <Search
            value={search}
            onChange={setSearch}
            placeholder={t("Search suppliers or cities", "Tìm nhà cung cấp hoặc thành phố")}
          />
        </div>
        <Table
          rows={rows}
          head={
            <>
              <th>{t("Supplier", "Nhà cung cấp")}</th>
              <th>{t("City", "Thành phố")}</th>
              <th>{t("Contact", "Liên hệ")}</th>
              <th>{t("Offers", "Báo giá")}</th>
              <th>{t("Status", "Trạng thái")}</th>
            </>
          }
          render={(s) => (
            <tr key={s.id}>
              <td>
                <Link className="link" href={"/suppliers/" + s.id}>
                  {s.name}
                </Link>
                <div className="muted small">
                  {s.id} · v{s.version}
                </div>
              </td>
              <td>{s.city}</td>
              <td>{s.email}</td>
              <td>
                <Link className="link" href={"/offers?supplier=" + s.id}>
                  {w.offers.filter((o) => o.supplier === s.id).length}
                </Link>
              </td>
              <td>
                <Status value={s.active ? "ACTIVE" : "INACTIVE"} />
              </td>
            </tr>
          )}
        />
      </div>
      {add && <SupplierForm onClose={() => setAdd(false)} />}
    </>
  )
}
export function SupplierDetail({ supplier: s }: { supplier: Supplier }) {
  const { t, w, money, can } = useApp()
  const [tab, setTab] = useState("offers")
  const [editing, setEditing] = useState(false)
  const orders = w.orders.filter((o) => o.supplier === s.id)
  return (
    <>
      <Back href="/suppliers">{t("Suppliers", "Nhà cung cấp")}</Back>
      <PageHeader title={s.name} subtitle={s.id + " · v" + s.version + " · " + s.city + " · " + s.email + " · VND"}>
        <Status value={s.active ? "ACTIVE" : "INACTIVE"} />
        {can("Buyer", "Admin") && (
          <Button variant="outline" onClick={() => setEditing(true)}>
            <Pencil />
            {t("Edit supplier", "Sửa nhà cung cấp")}
          </Button>
        )}
      </PageHeader>
      <section className="panel stack">
        <Tabs
          value={tab}
          onChange={setTab}
          items={[
            {
              value: "offers",
              label: t("Offers", "Báo giá"),
              count: w.offers.filter((o) => o.supplier === s.id).length,
            },
            { value: "codes", label: t("Mappings", "Mã liên kết") },
            ...(can("Approver", "Buyer", "Warehouse", "Finance")
              ? [{ value: "orders", label: t("Order history", "Lịch sử đơn"), count: orders.length }]
              : []),
          ]}
        />
        {tab === "offers" && <OfferList supplier={s.id} />}
        {tab === "codes" && <Mappings supplier={s.id} />}
        {tab === "orders" && (
          <Table
            rows={orders}
            head={
              <>
                <th>{t("Purchase order", "Đơn mua")}</th>
                <th>{t("Status", "Trạng thái")}</th>
                <th className="numeric">{t("Total", "Tổng")}</th>
              </>
            }
            render={(o) => (
              <tr key={o.id}>
                <td>
                  <Link href={"/purchase-orders/" + o.id} className="link">
                    {o.id} · {o.title}
                  </Link>
                </td>
                <td>
                  <Status value={o.status} />
                </td>
                <td className="numeric">{money(o.total)}</td>
              </tr>
            )}
          />
        )}
      </section>
      {editing && <SupplierForm supplier={s} onClose={() => setEditing(false)} />}
    </>
  )
}
