import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { useState } from "react"
import { Archive, ArchiveRestore, Download, FileUp, Plus, Pencil, SearchCheck } from "lucide-react"
import { Badge, Button, Modal, PageHeader, Search, Status, Tabs } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { Product, CatalogImport } from "@/lib/model"
import { csv, productFields, productMatches } from "./format"
import { Back, download, fields, reasonLabel, SupplierFilter, Table, SkuSelect } from "./shared"
import { Upload } from "./upload"
import { OfferList } from "./offers"

export function Catalog() {
  const { w, t, can } = useApp()
  const [search, setSearch] = useState("")
  const [filter, setFilter] = useState("")
  const [manufacturer, setManufacturer] = useState("")
  const [upload, setUpload] = useState(false)
  const write = can("Admin", "Catalog")
  const active = w.products.filter((p) => p.active)
  const data = w.products.filter(
    (p) =>
      productMatches(search, p) &&
      (!manufacturer || p.manufacturer === manufacturer) &&
      (!filter || (p.active ? "active" : "archived") === filter),
  )
  const exportCsv = () =>
    download(
      "catalog.csv",
      csv([
        [...productFields, "version", "active"],
        ...data.map((p) => [...productFields.map((k) => p[k]), p.version, String(p.active)]),
      ]),
    )
  return (
    <>
      <PageHeader
        title={t("Product catalog", "Danh mục sản phẩm")}
        subtitle={t(
          "Search verified products and inspect their revisions.",
          "Tìm sản phẩm đã xác minh và kiểm tra từng phiên bản.",
        )}
      >
        <Button variant="outline" onClick={exportCsv} disabled={!data.length}>
          <Download />
          {t("Export CSV", "Xuất CSV")}
        </Button>
        {write && (
          <>
            <Button variant="outline" onClick={() => setUpload(true)}>
              <FileUp />
              {t("Import", "Nhập tệp")}
            </Button>
            <Button asChild>
              <Link href="/catalog/new">
                <Plus />
                {t("New SKU", "Tạo SKU")}
              </Link>
            </Button>
          </>
        )}
      </PageHeader>
      <section className="panel stack">
        <div className="between">
          <Tabs
            value={filter}
            onChange={setFilter}
            items={[
              { value: "", label: t("All", "Tất cả"), count: w.products.length },
              { value: "active", label: t("Active", "Đang dùng"), count: active.length },
              { value: "archived", label: t("Archived", "Lưu trữ"), count: w.products.length - active.length },
            ]}
          />
          <div className="row small muted">
            <SearchCheck size={17} />
            {t("Local search · current revisions", "Tìm cục bộ · phiên bản hiện hành")}
            <Badge>{t("Vector index offline", "Chưa kết nối chỉ mục véc-tơ")}</Badge>
          </div>
        </div>
        <div className="toolbar">
          <Search
            value={search}
            onChange={setSearch}
            placeholder={t("Search SKU, ingredient or strength", "Tìm SKU, hoạt chất hoặc hàm lượng")}
          />
          <select
            aria-label={t("Manufacturer", "Nhà sản xuất")}
            value={manufacturer}
            onChange={(e) => setManufacturer(e.target.value)}
          >
            <option value="">{t("All manufacturers", "Tất cả nhà sản xuất")}</option>
            {[...new Set(w.products.map((p) => p.manufacturer))].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </div>
        <Table
          rows={data}
          head={
            <>
              <th>{t("Product / SKU", "Sản phẩm / SKU")}</th>
              <th>{t("Ingredients / strength", "Hoạt chất / hàm lượng")}</th>
              <th>{t("Form / route / release", "Dạng / đường dùng / phóng thích")}</th>
              <th>{t("Manufacturer", "Nhà sản xuất")}</th>
              <th>{t("Pack", "Quy cách")}</th>
              <th>{t("Status", "Trạng thái")}</th>
            </>
          }
          render={(p) => (
            <tr key={p.id}>
              <td>
                <Link className="link rec-name" href={"/catalog/" + p.id}>
                  {p.name}
                </Link>
                <div className="muted small">
                  {p.id} · v{p.version}
                </div>
              </td>
              <td>
                {p.ingredient}
                <div data-testid="sku-strength" className="small muted">
                  {p.strength}
                </div>
              </td>
              <td>
                {p.form}
                <div className="small muted">
                  {p.route} · {p.release}
                </div>
              </td>
              <td>{p.manufacturer}</td>
              <td data-testid="sku-pack">{p.pack}</td>
              <td>
                <Status value={p.active ? "ACTIVE" : "ARCHIVED"} />
              </td>
            </tr>
          )}
        />
      </section>
      {write && w.imports.length > 0 && (
        <section className="panel stack">
          <h2>{t("Import history", "Lịch sử nhập tệp")}</h2>
          {w.imports.map((i) => (
            <div key={i.id} className="between">
              <Link className="link" href={"/catalog/imports/" + i.id}>
                {i.filename}
              </Link>
              <span className="muted small">
                {i.rows.filter((r) => r.committed).length} / {i.rows.length} {t("imported", "đã nhập")}
              </span>
            </div>
          ))}
        </section>
      )}
      {upload && <Upload catalog onClose={() => setUpload(false)} />}
    </>
  )
}
export function ProductForm({ product, onClose }: { product?: Product; onClose?: () => void }) {
  const { t, act, pending, go } = useApp()
  const names = fields(t)
  const [confirm, setConfirm] = useState<Record<string, FormDataEntryValue>>()
  const title = product ? t("Edit SKU", "Sửa SKU") : t("Create SKU", "Tạo SKU")
  const submit = async () => {
    if (!confirm) return
    const result = await act(product ? "records.updateProduct" : "records.createProduct", {
      ...confirm,
      units: Number(confirm.units),
    })
    if (result) {
      setConfirm(undefined)
      onClose?.()
      if (result.href) go(result.href)
    }
  }
  return (
    <>
      <Back href="/catalog">{t("Product catalog", "Danh mục sản phẩm")}</Back>
      <PageHeader
        title={title}
        subtitle={t(
          "Enter complete commercial identity. Separate combination ingredients and strengths with + in matching order.",
          "Nhập đủ định danh thương mại. Tách hoạt chất và hàm lượng tương ứng bằng dấu +.",
        )}
      />
      <form
        className="panel stack"
        onSubmit={(e) => {
          e.preventDefault()
          setConfirm(Object.fromEntries(new FormData(e.currentTarget)))
        }}
      >
        <div className="fields">
          {productFields.map((k) => (
            <label key={k} className="field">
              {names[k]}
              <input
                name={k}
                required
                readOnly={!!product && k === "id"}
                defaultValue={product?.[k]}
                type={k === "units" ? "number" : "text"}
                min={k === "units" ? 1 : undefined}
                max={k === "units" ? 1000000 : undefined}
                maxLength={k === "code" || k === "id" ? 60 : 160}
                pattern={k === "code" || k === "id" ? "[A-Za-z0-9][A-Za-z0-9_.\\-]*" : undefined}
              />
            </label>
          ))}
        </div>
        <p className="notice">
          {t(
            "Use letters, digits, periods, hyphens or underscores for SKU and code. Each identifier must be unique.",
            "Dùng chữ, số, dấu chấm, gạch ngang hoặc gạch dưới cho SKU và mã. Mỗi mã phải là duy nhất.",
          )}
        </p>
        <div className="actions">
          <Button variant="outline" onClick={() => (onClose ? onClose() : go("/catalog"))}>
            {t("Cancel", "Hủy")}
          </Button>
          <Button type="submit" disabled={pending}>
            {t("Review changes", "Kiểm tra thay đổi")}
          </Button>
        </div>
      </form>
      {confirm && (
        <Modal
          open
          onClose={() => setConfirm(undefined)}
          title={product ? t("Publish a new revision", "Phát hành phiên bản mới") : title}
          footer={
            <>
              <Button variant="outline" onClick={() => setConfirm(undefined)}>
                {t("Back", "Quay lại")}
              </Button>
              <Button disabled={pending} onClick={submit}>
                {t("Save SKU", "Lưu SKU")}
              </Button>
            </>
          }
        >
          <dl className="rec-values">
            {productFields.map((k) => (
              <div key={k}>
                <dt>{names[k]}</dt>
                <dd>{String(confirm[k])}</dd>
              </div>
            ))}
          </dl>
          {product && (
            <p className="notice warning">
              {t(
                "This invalidates previous offer revisions, identifier mappings and unconsumed matches for this SKU.",
                "Phiên bản mới vô hiệu hóa báo giá, mã liên kết và kết quả đối chiếu chưa dùng của SKU này.",
              )}
            </p>
          )}
        </Modal>
      )}
    </>
  )
}
export function Mappings({ product, supplier }: { product?: Product; supplier?: string }) {
  const { t, w, actor, can, act, pending } = useApp()
  const [open, setOpen] = useState(false)
  const [sku, setSku] = useState(product?.id ?? "")
  const [scope, setScope] = useState(supplier ?? "")
  const [decision, setDecision] = useState<{
    id: string
    value: string
    supplier: string
    decision: "approve" | "revoke"
  }>()
  const rows = (product ? [product] : w.products).flatMap((p) =>
    (p.aliases ?? []).filter((a) => !supplier || a.supplier === supplier).map((a) => ({ p, a })),
  )
  const write = can("Catalog", "Admin")
  return (
    <>
      <div className="between">
        <h3>{t("Identifiers & supplier codes", "Định danh và mã nhà cung cấp")}</h3>
        {write && (
          <Button
            variant="outline"
            size="sm"
            disabled={product?.active === false}
            onClick={() => setOpen(true)}
          >
            <Plus />
            {t("Propose code", "Đề xuất mã")}
          </Button>
        )}
      </div>
      <Table
        rows={rows}
        head={
          <>
            <th>{t("Code", "Mã")}</th>
            <th>SKU</th>
            <th>{t("Supplier", "Nhà cung cấp")}</th>
            <th>{t("Status", "Trạng thái")}</th>
            <th>{t("Proposed by", "Người đề xuất")}</th>
            {write && <th>{t("Action", "Thao tác")}</th>}
          </>
        }
        render={({ p, a }, i) => {
          const enabled = a.version === p.version && p.active
          const approve = a.status === "PENDING" && enabled
          return (
            <tr key={i}>
              <td>{a.value}</td>
              <td>
                {p.id} · v{a.version}
              </td>
              <td>{w.suppliers.find((s) => s.id === a.supplier)?.name ?? t("Internal", "Nội bộ")}</td>
              <td>
                <Status value={enabled ? a.status : "INACTIVE"} />
              </td>
              <td>{w.members.find((m) => m.id === a.proposer)?.name ?? a.proposer}</td>
              {write && (
                <td>
                  {a.status !== "REVOKED" && (
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={!p.active || pending || (approve && actor.id === a.proposer)}
                      onClick={() =>
                        setDecision({
                          id: p.id,
                          value: a.value,
                          supplier: a.supplier,
                          decision: approve ? "approve" : "revoke",
                        })
                      }
                    >
                      {approve
                        ? actor.id === a.proposer
                          ? t("Awaiting independent approval", "Chờ người khác duyệt")
                          : t("Approve", "Duyệt")
                        : t("Revoke", "Thu hồi")}
                    </Button>
                  )}
                </td>
              )}
            </tr>
          )
        }}
      />
      {open && (
        <Modal open onClose={() => setOpen(false)} title={t("Propose an identifier", "Đề xuất mã định danh")}>
          <form
            className="stack"
            onSubmit={async (e) => {
              e.preventDefault()
              if (
                await act("records.mapping", {
                  id: sku,
                  supplier: scope,
                  value: new FormData(e.currentTarget).get("value"),
                  decision: "propose",
                })
              )
                setOpen(false)
            }}
          >
            {product ? (
              <strong>
                {product.id} · {product.name}
              </strong>
            ) : (
              <SkuSelect required value={sku} onChange={setSku} />
            )}
            {!supplier && (
              <label className="field">
                {t("Supplier", "Nhà cung cấp")}
                <SupplierFilter active required value={scope} onChange={setScope} />
              </label>
            )}
            <label className="field">
              {t("Supplier product code", "Mã sản phẩm của nhà cung cấp")}
              <input name="value" maxLength={60} required />
            </label>
            <p className="notice">
              {t(
                "The code will require independent catalog approval.",
                "Mã cần được người quản lý danh mục khác phê duyệt.",
              )}
            </p>
            <div className="actions">
              <Button type="submit" disabled={pending}>
                {t("Propose code", "Đề xuất mã")}
              </Button>
            </div>
          </form>
        </Modal>
      )}
      {decision && (
        <Modal
          open
          onClose={() => setDecision(undefined)}
          title={
            decision.decision === "approve"
              ? t("Verify identifier", "Xác minh mã")
              : t("Revoke identifier", "Thu hồi mã")
          }
          footer={
            <Button
              disabled={pending}
              onClick={async () => {
                if (await act("records.mapping", decision)) setDecision(undefined)
              }}
            >
              {t("Confirm", "Xác nhận")}
            </Button>
          }
        >
          <strong>
            {decision.value} → {decision.id}
          </strong>
          <p>{w.suppliers.find((s) => s.id === decision.supplier)?.name}</p>
        </Modal>
      )}
    </>
  )
}
export function ProductDetails({ product: p }: { product: Product }) {
  const { can, t, act, pending } = useApp()
  const query = useSearchParams()
  const [tab, setTab] = useState(query.has("revision") ? "history" : "identity")
  const [editing, setEditing] = useState(false)
  const [archive, setArchive] = useState(false)
  const names = fields(t)
  const label = p.active ? t("Archive", "Lưu trữ") : t("Restore", "Khôi phục")
  if (editing) return <ProductForm product={p} onClose={() => setEditing(false)} />
  return (
    <>
      <Back href="/catalog">{t("Product catalog", "Danh mục sản phẩm")}</Back>
      <PageHeader title={p.name} subtitle={p.id + " · v" + p.version}>
        <Status value={p.active ? "ACTIVE" : "ARCHIVED"} />
        {can("Admin", "Catalog") && (
          <>
            <Button variant="outline" onClick={() => setArchive(true)}>
              {p.active ? <Archive /> : <ArchiveRestore />}
              {label}
            </Button>
            <Button onClick={() => setEditing(true)}>
              <Pencil />
              {t("Edit SKU", "Sửa SKU")}
            </Button>
          </>
        )}
      </PageHeader>
      <section className="panel stack">
        <Tabs
          items={[
            { value: "identity", label: t("Identity", "Định danh") },
            { value: "codes", label: t("Mappings", "Mã liên kết") },
            { value: "offers", label: t("Offers", "Báo giá") },
            { value: "history", label: t("Revisions", "Phiên bản"), count: p.version },
          ]}
          value={tab}
          onChange={setTab}
        />
        {tab === "identity" && (
          <dl className="rec-values rec-columns">
            {productFields.map((k) => (
              <div key={k}>
                <dt>{names[k]}</dt>
                <dd>{p[k]}</dd>
              </div>
            ))}
          </dl>
        )}
        {tab === "codes" && <Mappings product={p} />}
        {tab === "offers" && <OfferList sku={p.id} />}
        {tab === "history" &&
          [p, ...p.history.map((s) => JSON.parse(s) as Product)].map((rev) => (
            <details
              key={rev.version}
              className="rec-history"
              open={rev.version === (Number(query.get("revision")) || p.version)}
            >
              <summary>
                v{rev.version} · {rev.name}
              </summary>
              <dl className="rec-values rec-columns">
                {productFields.map((k) => (
                  <div key={k}>
                    <dt>{names[k]}</dt>
                    <dd>{rev[k]}</dd>
                  </div>
                ))}
              </dl>
            </details>
          ))}
      </section>
      {archive && (
        <Modal
          open
          title={label + " · " + p.id}
          onClose={() => setArchive(false)}
          footer={
            <Button
              disabled={pending}
              onClick={async () => {
                if (await act("records.archiveProduct", { id: p.id })) setArchive(false)
              }}
            >
              {label}
            </Button>
          }
        >
          <p>
            {t(
              "A new revision will invalidate existing offers and unconsumed matches. Historical orders remain available.",
              "Phiên bản mới sẽ vô hiệu báo giá và kết quả đối chiếu chưa dùng. Đơn cũ vẫn được giữ lại.",
            )}
          </p>
        </Modal>
      )}
    </>
  )
}
export function ImportPreview({ batch }: { batch: CatalogImport }) {
  const { t, act, pending } = useApp()
  const rows = batch.rows.map((r, i) => ({ ...r, i }))
  const valid = rows.filter((r) => !r.error && !r.committed)
  const [chosen, setChosen] = useState(() => valid.map((r) => r.i))
  const [open, setOpen] = useState(false)
  const [filter, setFilter] = useState("")
  const selected = valid.filter((r) => chosen.includes(r.i))
  const groups = [
    { value: "", label: t("All rows", "Tất cả dòng"), rows },
    { value: "valid", label: t("Valid", "Hợp lệ"), rows: valid },
    { value: "errors", label: t("Errors", "Lỗi"), rows: rows.filter((r) => r.error) },
    { value: "done", label: t("Imported", "Đã nhập"), rows: rows.filter((r) => r.committed) },
  ]
  return (
    <>
      <Back href="/catalog">{t("Product catalog", "Danh mục sản phẩm")}</Back>
      <PageHeader title={t("Import preview", "Xem trước dữ liệu")} subtitle={batch.id + " · " + batch.filename}>
        <Button disabled={pending || !selected.length} onClick={() => setOpen(true)}>
          {t("Import selected", "Nhập đã chọn")} ({selected.length})
        </Button>
      </PageHeader>
      <div className="panel stack">
        <Tabs items={groups.map((g) => ({ ...g, count: g.rows.length }))} value={filter} onChange={setFilter} />
        <Table
          rows={groups.find((g) => g.value === filter)?.rows ?? []}
          head={
            <>
              <th>
                <input
                  aria-label={t("Select all valid rows", "Chọn mọi dòng hợp lệ")}
                  type="checkbox"
                  disabled={!valid.length}
                  checked={!!valid.length && selected.length === valid.length}
                  onChange={(e) => setChosen(e.target.checked ? valid.map((r) => r.i) : [])}
                />
              </th>
              <th>#</th>
              <th>SKU</th>
              <th>{t("Product", "Sản phẩm")}</th>
              <th>{t("Identity", "Định danh")}</th>
              <th>{t("Result", "Kết quả")}</th>
            </>
          }
          render={({ product: p, i, error, committed }) => (
            <tr key={i}>
              <td>
                <input
                  aria-label={t("Row ", "Dòng ") + (i + 2)}
                  type="checkbox"
                  disabled={!!error || committed}
                  checked={!committed && chosen.includes(i)}
                  onChange={(e) => setChosen(e.target.checked ? [...chosen, i] : chosen.filter((n) => n !== i))}
                />
              </td>
              <td>{i + 2}</td>
              <td>
                {p.id}
                <div className="muted small">{p.code}</div>
              </td>
              <td>
                {p.name}
                <div className="muted small">{p.manufacturer}</div>
              </td>
              <td>
                {p.ingredient} · {p.strength}
                <div className="muted small">
                  {p.form} · {p.pack}
                </div>
              </td>
              <td>
                {error ? (
                  <Badge tone="danger">{reasonLabel(t, error)}</Badge>
                ) : committed ? (
                  <Link className="link" href={"/catalog/" + p.id}>
                    {t("Imported", "Đã nhập")}
                  </Link>
                ) : (
                  <Badge tone="success">{t("Valid", "Hợp lệ")}</Badge>
                )}
              </td>
            </tr>
          )}
        />
      </div>
      {open && (
        <Modal
          open
          onClose={() => setOpen(false)}
          title={t("Publish selected SKUs", "Phát hành SKU đã chọn")}
          footer={
            <Button
              disabled={pending}
              onClick={async () => {
                if (await act("records.commit", { id: batch.id, rows: selected.map((r) => r.i) })) {
                  setChosen([])
                  setOpen(false)
                }
              }}
            >
              {t("Confirm import", "Xác nhận nhập")}
            </Button>
          }
        >
          <p>
            {selected.length} {t("selected", "đã chọn")} · {rows.length - selected.length}{" "}
            {t("skipped", "bỏ qua")}
          </p>
          <p className="small muted">{batch.filename}</p>
        </Modal>
      )}
    </>
  )
}
