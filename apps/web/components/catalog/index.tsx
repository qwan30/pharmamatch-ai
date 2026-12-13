"use client"
import { useState } from "react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { Filter, Plus } from "lucide-react"
import { z } from "zod"
import type { Alias, CatalogIndexStatus, SKU, Supplier } from "@/lib/core.generated"
import { useApp, type Translate } from "@/lib/app"
import { Button, Empty, PageHeader, Search, Status, Tabs, Badge } from "@/components/ui"
import { Results, useDirectory, useList, useResource, useSave } from "./api"
import { Back, Grid, Confirm, Identity, Strengths, Packaging } from "./shared"
import { ImportView, FileActions } from "./imports"
import { ProductForm, Taxonomy } from "./product"
import { Suppliers, SupplierDetail } from "./suppliers"
import { Offers } from "./offers"
import "./catalog.css"

export default function Catalog() {
  const { path, w, t } = useApp()
  const [, area, id, child, extra] = path.split("/")
  const write = w.permissions?.includes("catalog.write")
  if (
    !w.permissions?.includes("catalog.read") ||
    (area === "catalog" && (id === "new" || id === "imports") && !write)
  )
    return <Empty title={t("Access restricted", "Không có quyền truy cập")} />
  if (!extra) {
    if (!child) {
      if (area === "catalog") {
        if (!id) return <CatalogList />
        if (id === "new") return <ProductForm />
        if (z.uuid().safeParse(id).success) return <Detail id={id} />
      }
      if (area === "suppliers") {
        if (!id) return <Suppliers />
        if (z.uuid().safeParse(id).success) return <SupplierDetail id={id} />
      }
      if (area === "offers" && (!id || id === "compare")) return <Offers compare={id === "compare"} />
    }
    if (area === "catalog" && id === "imports" && child && z.uuid().safeParse(child).success)
      return <ImportView id={child} />
  }
  return (
    <Empty title={t("Page not found", "Không tìm thấy trang")}>
      <Link className="link" href="/catalog">
        {t("Products & SKUs", "Sản phẩm & SKU")}
      </Link>
    </Empty>
  )
}
function qualityNames(t: Translate): Record<string, string> {
  return {
    MISSING_IDENTITY: t("Incomplete identity", "Thiếu thông tin định danh"),
    DUPLICATE_SIGNATURE: t("Duplicate identity", "Trùng định danh"),
    STALE_REFERENCE: t("Outdated reference", "Tham chiếu đã cũ"),
    AMBIGUOUS_ALIAS: t("Ambiguous alias", "Tên gọi không rõ ràng"),
    IDENTITY_CONFLICT: t("Identity conflict", "Xung đột định danh"),
  }
}
function Quality({ sku }: { sku: SKU }) {
  const { t } = useApp()
  const labels = qualityNames(t)
  return (
    <div className="row">
      {sku.quality?.map((flag) => (
        <Badge tone="warning" key={flag}>
          {labels[flag] ?? flag}
        </Badge>
      ))}
    </div>
  )
}
function CatalogList() {
  const { t, w } = useApp()
  const [query, setQuery] = useState("")
  const [expanded, toggle] = useState(false)
  const [filters, setFilters] = useState<Record<string, string>>({})
  const [status, select] = useState("")
  const applied = { ...filters, status }
  const write = w.permissions?.includes("catalog.write")
  const fields: Record<string, string> = {
    brand: t("Brand", "Tên thương mại"),
    ingredient: t("Ingredient", "Hoạt chất"),
    strength: t("Strength", "Hàm lượng"),
    form: t("Dosage form", "Dạng bào chế"),
    manufacturer: t("Manufacturer", "Nhà sản xuất"),
    pack: t("Pack", "Quy cách"),
  }
  const reset = () => {
    setQuery("")
    setFilters({})
    select("")
  }
  return (
    <>
      <PageHeader
        title={t("Products & SKUs", "Sản phẩm & SKU")}
        subtitle={t(
          "Check ingredients, strengths and packaging before using a product.",
          "Kiểm tra hoạt chất, hàm lượng và quy cách trước khi sử dụng sản phẩm.",
        )}
      >
        <FileActions filters={applied} />
        {write && (
          <Button asChild>
            <Link href="/catalog/new">
              <Plus />
              {t("New SKU", "Tạo SKU")}
            </Link>
          </Button>
        )}
      </PageHeader>
      <CatalogIndexPanel />
      <div className="between">
        <Tabs
          items={[
            { value: "", label: t("All", "Tất cả") },
            { value: "ACTIVE", label: t("Active", "Hoạt động") },
            { value: "DRAFT", label: t("Draft", "Nháp") },
            { value: "ARCHIVED", label: t("Archived", "Lưu trữ") },
          ]}
          value={status}
          onChange={select}
        />
        {write && <Taxonomy />}
      </div>
      <form
        className="stack"
        onSubmit={(event) => {
          event.preventDefault()
          const data = new FormData(event.currentTarget)
          const next: Record<string, string> = {}
          for (const [k, v] of data) if (String(v).trim()) next[k] = String(v).trim()
          setFilters({ ...(expanded ? next : filters), q: query.trim() })
        }}
      >
        <div className="master-filters">
          <Search
            placeholder={t(
              "Search SKU, brand, identifier or alias",
              "Tìm SKU, tên, mã định danh hoặc tên khác",
            )}
            value={query}
            onChange={(value) => {
              setQuery(value)
              if (!value) setFilters({ ...filters, q: "" })
            }}
          />
          <Button variant="outline" aria-expanded={expanded} onClick={() => toggle(!expanded)}>
            <Filter />
            {t("Filters", "Bộ lọc")}
          </Button>
          <Button type="submit">{t("Search", "Tìm kiếm")}</Button>
        </div>
        {expanded && (
          <div className="panel master-group" key={JSON.stringify(filters)}>
            {Object.entries(fields).map(([name, label]) => (
              <label className="field" key={name}>
                {label}
                <input name={name} maxLength={120} defaultValue={filters[name]} />
              </label>
            ))}
            <label className="field">
              {t("Data quality", "Chất lượng dữ liệu")}
              <select name="quality" defaultValue={filters.quality}>
                <option value="">{t("All", "Tất cả")}</option>
                {Object.entries(qualityNames(t)).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <Button variant="outline" onClick={reset}>
              {t("Reset filters", "Đặt lại bộ lọc")}
            </Button>
          </div>
        )}
        {!expanded && Object.values(filters).some(Boolean) && (
          <div className="row small muted">
            {Object.values(filters).filter(Boolean).join(" · ")}
            <Button size="sm" variant="ghost" onClick={reset}>
              {t("Reset filters", "Đặt lại bộ lọc")}
            </Button>
          </div>
        )}
      </form>
      <Products key={JSON.stringify(applied)} filters={applied} reset={reset} />
    </>
  )
}
function CatalogIndexPanel() {
  const { t, w, date } = useApp()
  const indexQuery = useResource<CatalogIndexStatus>("catalog/index/status")
  const idx = indexQuery.data?.data
  const canRebuild = !!w.permissions?.includes("org.manage")
  if (!idx) return null
  return (
    <section className="frame" aria-label={t("Catalog search index", "Chỉ mục tìm kiếm danh mục")}>
      <div className="panel between">
        <div className="stack">
          <div className="row">
            <strong>{t("Search index", "Chỉ mục tìm kiếm")}</strong>
            <Status value={idx.status} />
            {idx.stale && <Badge tone="warning">{t("Stale", "Cần cập nhật")}</Badge>}
            <span className="small muted">
              {idx.activeGeneration ?? t("Uninitialized", "Chưa khởi tạo")} ·{" "}
              <strong className="numeric">
                {idx.indexedSkuCount} / {idx.activeSkuCount}
              </strong>{" "}
              {t("SKUs indexed", "SKU đã lập chỉ mục")}
              {idx.lagCount > 0 ? ` · ${idx.lagCount} ${t("lagging", "chưa đồng bộ")}` : ""}
            </span>
          </div>
          <div className="small muted">
            {idx.embeddingModel} · {idx.sparseModel} · {idx.rerankerModel}
            {idx.lastPromotedAt ? ` · ${t("Promoted", "Kích hoạt")} ${date(idx.lastPromotedAt)}` : ""}
          </div>
        </div>
        {canRebuild && (
          <Confirm
            label={t("Rebuild index", "Xây dựng lại chỉ mục")}
            target={idx.activeGeneration ?? t("Catalog index", "Chỉ mục danh mục")}
            path="catalog/index/rebuild"
            description={t(
              "Build a fresh versioned Qdrant generation from active SQL SKU revisions and promote atomically after count verification.",
              "Tạo thế hệ chỉ mục Qdrant mới từ các phiên bản SKU SQL hiện hành và chuyển đổi nguyên tử sau khi đối chiếu số lượng.",
            )}
            reason
          />
        )}
      </div>
    </section>
  )
}
function Products({ filters, reset }: { filters: Record<string, string>; reset: () => void }) {
  const { t } = useApp()
  const query = useList<SKU>(filters.q ? "catalog/search" : "catalog/skus", filters)
  return (
    <Results query={query}>
      <Grid
        name={t("Catalog", "Danh mục")}
        rows={query.rows}
        identify={(s) => s.id}
        columns={[
          [t("Product & SKU", "Sản phẩm & SKU"), (s) => <Identity sku={s} />],
          [t("Ingredients & strengths", "Hoạt chất & hàm lượng"), (s) => <Strengths sku={s} />],
          [
            t("Form & route", "Dạng & đường dùng"),
            (s) => (
              <>
                {s.dosageForm || "—"}
                <div className="small muted">
                  {s.route} · {s.releaseType}
                </div>
              </>
            ),
          ],
          [t("Manufacturer", "Nhà sản xuất"), (s) => s.manufacturerCode || "—"],
          [t("Pack", "Quy cách"), (s) => <Packaging sku={s} />],
          [
            t("Status", "Trạng thái"),
            (s) => (
              <>
                <Status value={s.status} />
                <Quality sku={s} />
              </>
            ),
          ],
        ]}
        empty={
          <Empty title={t("No products found", "Không tìm thấy sản phẩm")}>
            {Object.values(filters).some(Boolean) && (
              <Button onClick={reset} variant="outline">
                {t("Reset filters", "Đặt lại bộ lọc")}
              </Button>
            )}
          </Empty>
        }
      />
      {query.pager}
    </Results>
  )
}
function Detail({ id }: { id: string }) {
  const { t, w } = useApp()
  const revision = useSearchParams()?.get("revision")
  const [editing, edit] = useState<SKU>()
  const path = "catalog/skus/" + id
  const product = useResource<SKU>(path + (revision ? "/revisions/" + encodeURIComponent(revision) : ""))
  const versions = useDirectory<SKU>(path + "/revisions")
  const sku = product.data?.data
  const editable = w.permissions?.includes("catalog.write") && !revision && sku?.status !== "ARCHIVED"
  if (editing && editable) return <ProductForm product={editing} cancel={() => edit(undefined)} />
  return (
    <>
      <Back href="/catalog">{t("Products & SKUs", "Sản phẩm & SKU")}</Back>
      <Results query={product}>
        {sku && (
          <>
            <PageHeader
              title={sku.brand || sku.skuCode}
              subtitle={
                <span>
                  {sku.skuCode} · {t("Revision", "Phiên bản")} {sku.revision} <Status value={sku.status} />
                </span>
              }
            >
              {editable && (
                <>
                  <Confirm
                    label={t("Archive SKU", "Lưu trữ SKU")}
                    target={sku.skuCode}
                    path={path + "/archive"}
                    version={sku.version}
                    description={t(
                      "Remove this package from new orders and keep its revision history.",
                      "Ngừng sử dụng quy cách này cho đơn mới và giữ lịch sử phiên bản.",
                    )}
                    danger
                  />
                  <Button onClick={() => edit(sku)}>{t("Edit SKU", "Sửa SKU")}</Button>
                </>
              )}
            </PageHeader>
            <Results query={versions}>
              <nav aria-label={t("Revision history", "Lịch sử phiên bản")} className="row">
                <Button variant={!revision ? "primary" : "outline"} size="sm" asChild>
                  <Link href={"/catalog/" + id}>{t("Current", "Hiện tại")}</Link>
                </Button>
                {versions.data?.map((v) => (
                  <Button
                    size="sm"
                    key={v.revision}
                    asChild
                    variant={revision === String(v.revision) ? "primary" : "outline"}
                  >
                    <Link href={"/catalog/" + id + "?revision=" + v.revision}>
                      {t("Revision", "Phiên bản")} {v.revision}
                    </Link>
                  </Button>
                ))}
              </nav>
            </Results>
            <section className="panel stack">
              <h2>{t("Product identity", "Định danh sản phẩm")}</h2>
              <dl className="master-details">
                <div>
                  <dt>{t("Ingredients & strengths", "Hoạt chất & hàm lượng")}</dt>
                  <dd>
                    <Strengths sku={sku} />
                  </dd>
                </div>
                <div>
                  <dt>{t("Form, route & release", "Dạng, đường dùng & giải phóng")}</dt>
                  <dd>{[sku.dosageForm, sku.route, sku.releaseType].filter(Boolean).join(" · ") || "—"}</dd>
                </div>
                <div>
                  <dt>{t("Pack", "Quy cách")}</dt>
                  <dd>
                    <Packaging sku={sku} />
                  </dd>
                </div>
                <div>
                  <dt>{t("Manufacturer", "Nhà sản xuất")}</dt>
                  <dd>{sku.manufacturerCode || "—"}</dd>
                </div>
                <div>
                  <dt>{t("Generic name & family", "Tên gốc & nhóm")}</dt>
                  <dd>{[sku.genericName, sku.familyCode].filter(Boolean).join(" · ") || "—"}</dd>
                </div>
                <div>
                  <dt>{t("Source", "Nguồn")}</dt>
                  <dd>{sku.provenance || "—"}</dd>
                </div>
                <div>
                  <dt>{t("Identifiers", "Mã định danh")}</dt>
                  <dd>
                    {sku.identifiers?.length
                      ? sku.identifiers.map((i) => (
                          <div key={i.kind + i.value}>
                            {i.kind} · {i.value}{" "}
                            <Badge tone={i.verified ? "success" : "warning"}>
                              {i.verified ? t("Verified", "Đã xác minh") : t("Unverified", "Chưa xác minh")}
                            </Badge>
                          </div>
                        ))
                      : "—"}
                  </dd>
                </div>
                <div>
                  <dt>{t("Identity signature", "Chữ ký định danh")}</dt>
                  <dd className="master-source">{sku.identitySignature || "—"}</dd>
                </div>
              </dl>
              <Quality sku={sku} />
            </section>
            {!revision && <Aliases sku={sku} />}
          </>
        )}
      </Results>
    </>
  )
}
function Aliases({ sku }: { sku: SKU }) {
  const { w, t, actor, notify } = useApp()
  const aliases = useList<Alias>("catalog/aliases", { skuId: sku.id })
  const suppliers = useDirectory<Supplier>("suppliers")
  const approve = w.permissions?.includes("alias.approve")
  const { save, feedback, pending } = useSave()
  return (
    <section className="stack">
      <h2>{t("Aliases", "Tên gọi khác")}</h2>
      <Results query={suppliers}>
        {w.permissions?.includes("catalog.write") && sku.status === "ACTIVE" && (
          <form
            className="master-group"
            onSubmit={async (e) => {
              e.preventDefault()
              const form = e.currentTarget
              const data = new FormData(form)
              const result = await save({
                path: "catalog/aliases",
                body: {
                  skuId: sku.id,
                  rawAlias: data.get("rawAlias"),
                  supplierId: data.get("supplierId") || undefined,
                },
              })
              if (result) {
                form.reset()
                notify(t("Alias proposed", "Đã đề xuất tên gọi"))
              }
            }}
          >
            <label className="field">
              {t("Alias", "Tên gọi khác")}
              <input name="rawAlias" maxLength={160} required />
            </label>
            <label className="field">
              {t("Supplier scope", "Phạm vi nhà cung cấp")}
              <select name="supplierId">
                <option value="">{t("All suppliers", "Tất cả nhà cung cấp")}</option>
                {suppliers.data
                  ?.filter((s) => s.status === "ACTIVE")
                  .map((s) => (
                    <option value={s.id} key={s.id}>
                      {s.name}
                    </option>
                  ))}
              </select>
            </label>
            <Button type="submit" disabled={pending}>
              {t("Propose alias", "Đề xuất tên")}
            </Button>
          </form>
        )}
        {feedback}
        <Results query={aliases}>
          <Grid
            name={t("Aliases", "Tên gọi khác")}
            rows={aliases.rows}
            identify={(a) => a.id}
            columns={[
              [t("Alias", "Tên gọi khác"), (a) => a.rawAlias],
              [
                t("Supplier", "Nhà cung cấp"),
                (a) =>
                  a.supplierId
                    ? (suppliers.data?.find((s) => s.id === a.supplierId)?.name ?? a.supplierId)
                    : t("All suppliers", "Tất cả nhà cung cấp"),
              ],
              [t("Status", "Trạng thái"), (a) => <Status value={a.status} />],
              [
                t("Review", "Xem xét"),
                (a) => (
                  <div className="row">
                    {a.status === "PROPOSED" &&
                      (a.proposedBy === actor.id ? (
                        <small>{t("Requires another reviewer", "Cần người khác duyệt")}</small>
                      ) : (
                        approve &&
                        sku.status === "ACTIVE" && (
                          <Confirm
                            label={t("Approve alias", "Duyệt tên")}
                            target={a.rawAlias}
                            path={"catalog/aliases/" + a.id + "/approve"}
                            version={a.version}
                            description={sku.skuCode + " · " + sku.brand}
                          />
                        )
                      ))}
                    {approve && a.status !== "REVOKED" && (
                      <Confirm
                        label={t("Revoke", "Thu hồi")}
                        target={a.rawAlias}
                        description={t(
                          "Stop using this alias to identify the product.",
                          "Ngừng dùng tên này để định danh sản phẩm.",
                        )}
                        path={"catalog/aliases/" + a.id + "/revoke"}
                        version={a.version}
                        danger
                      />
                    )}
                  </div>
                ),
              ],
            ]}
          />
          {aliases.pager}
        </Results>
      </Results>
    </section>
  )
}
