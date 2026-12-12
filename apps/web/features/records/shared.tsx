import { useState, type ReactNode } from "react"
import Link from "next/link"
import { ChevronLeft, ChevronRight, ArrowLeft } from "lucide-react"
import { Button, Empty } from "@/components/ui"
import { useApp, type Translate } from "@/lib/app"
import { statuses } from "@/lib/labels"
import type { SourceDoc } from "@/lib/model"
export const kindName = (t: Translate, kind: SourceDoc["kind"]) =>
  ({
    SUPPLIER_QUOTE: t("Supplier quote", "Báo giá"),
    PURCHASE_LIST: t("Purchase list", "Danh sách mua"),
    SUPPLIER_INVOICE: t("Supplier invoice", "Hóa đơn nhà cung cấp"),
  })[kind]
export const statusName = (t: Translate, value: string) =>
  statuses[value] ? t(statuses[value][0], statuses[value][1]) : value
export const fields = (t: Translate): Record<string, string> => ({
  id: "SKU",
  sku: t("Identifier", "Mã định danh"),
  name: t("Product name", "Tên sản phẩm"),
  strength: t("Strength", "Hàm lượng"),
  ingredient: t("Active ingredients", "Hoạt chất"),
  form: t("Dosage form", "Dạng bào chế"),
  manufacturer: t("Manufacturer", "Nhà sản xuất"),
  pack: t("Order pack", "Quy cách"),
  units: t("Units per pack", "Đơn vị mỗi hộp"),
  code: t("Verified code", "Mã xác minh"),
  category: t("Category", "Nhóm"),
  route: t("Route", "Đường dùng"),
  release: t("Release type", "Dạng phóng thích"),
  active: t("Revision", "Phiên bản"),
  source: t("Source", "Nguồn"),
})
export function reasonLabel(t: Translate, key: string) {
  const reasons: Record<string, string> = {
    VERIFIED_IDENTIFIER: t("Verified identifier", "Đã xác minh mã"),
    NO_CANDIDATE: t("No matching SKU found", "Không tìm thấy SKU phù hợp"),
    AWAITING_CONFIRMATION: t("Evidence complete. Confirm the exact SKU.", "Đủ bằng chứng. Xác nhận SKU chính xác."),
    INCOMPLETE_IDENTITY: t("Identity incomplete", "Thiếu thông tin định danh"),
    IDENTITY_GATE_FAILED: t("Conflicting product identity", "Xung đột định danh sản phẩm"),
    MANUAL_MATCHED: t("Confirmed by reviewer", "Người duyệt đã xác nhận"),
    REOPENED: t("Returned for review", "Cần xem xét lại"),
    CONFLICT_UNRESOLVED: t("Unresolved conflict", "Xung đột chưa giải quyết"),
    UNKNOWN_IDENTITY: t("Unknown identity", "Chưa rõ định danh"),
    DUPLICATE_ROW: t("Duplicate row", "Dòng trùng lặp"),
    NON_PRODUCT: t("Non-product row", "Không phải sản phẩm"),
    MISSING_VALUES: t("Missing or invalid quantity or price", "Thiếu hoặc sai số lượng hoặc giá"),
    STALE_PRODUCT: t("Catalog revision changed", "Phiên bản danh mục đã thay đổi"),
    DUPLICATE_CODE: t("Duplicate identifier", "Trùng mã định danh"),
    INVALID_PRODUCT: t("Invalid or incomplete identity", "Định danh thiếu hoặc không hợp lệ"),
    INTERRUPTED: t(
      "Processing interrupted. Retry to revalidate the source rows.",
      "Xử lý bị gián đoạn. Thử lại để kiểm tra nguồn.",
    ),
  }
  return reasons[key] ?? key
}
export function Back({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link href={href} className="rec-back link">
      <ArrowLeft size={15} />
      {children}
    </Link>
  )
}
export function Table<T>({
  rows,
  head,
  render,
}: {
  rows: T[]
  head: ReactNode
  render: (arg: T, i: number) => ReactNode
}) {
  const { t } = useApp()
  const [index, setIndex] = useState(0)
  const [size, setSize] = useState(25)
  const page = Math.min(index, Math.max(0, Math.ceil(rows.length / size) - 1))
  if (!rows.length) return <Empty title={t("No matching records", "Không có dữ liệu phù hợp")} />
  return (
    <div className="rec-table">
      <div className="table-wrap">
        <table>
          <thead>
            <tr>{head}</tr>
          </thead>
          <tbody>{rows.slice(page * size, (page + 1) * size).map((r, i) => render(r, i + page * size))}</tbody>
        </table>
      </div>
      {rows.length > 25 && (
        <div className="between muted small">
          <label className="row">
            {t("Rows per page", "Số dòng mỗi trang")}
            <select
              value={size}
              onChange={(e) => {
                setSize(+e.target.value)
                setIndex(0)
              }}
            >
              {[25, 50, 100].map((n) => (
                <option key={n}>{n}</option>
              ))}
            </select>
          </label>
          <div className="row">
            {page * size + 1}–{Math.min(rows.length, (page + 1) * size)} / {rows.length}
            <Button
              size="icon"
              aria-label={t("Previous page", "Trang trước")}
              variant="outline"
              disabled={!page}
              onClick={() => setIndex(page - 1)}
            >
              <ChevronLeft />
            </Button>
            <Button
              size="icon"
              aria-label={t("Next page", "Trang sau")}
              variant="outline"
              disabled={(page + 1) * size >= rows.length}
              onClick={() => setIndex(page + 1)}
            >
              <ChevronRight />
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}
export function download(name: string, body: string) {
  const a = document.createElement("a")
  a.href = URL.createObjectURL(new Blob(["\uFEFF", body], { type: "text/csv;charset=utf-8" }))
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
export function SupplierFilter({
  value,
  onChange,
  required = false,
  active = false,
}: {
  value: string
  onChange: (s: string) => void
  required?: boolean
  active?: boolean
}) {
  const { w, t } = useApp()
  return (
    <select
      aria-label={t("Supplier", "Nhà cung cấp")}
      required={required}
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      <option value="">
        {required ? t("Choose supplier", "Chọn nhà cung cấp") : t("All suppliers", "Tất cả nhà cung cấp")}
      </option>
      {w.suppliers
        .filter((s) => s.active || !active)
        .map((s) => (
          <option key={s.id} value={s.id}>
            {s.name}
          </option>
        ))}
    </select>
  )
}
export function SkuSelect({
  value,
  onChange,
  required = false,
}: {
  value: string
  onChange: (s: string) => void
  required?: boolean
}) {
  const { w, t } = useApp()
  return (
    <select aria-label="SKU" required={required} value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">{required ? t("Select SKU", "Chọn SKU") : t("All SKUs", "Tất cả SKU")}</option>
      {w.products
        .filter((p) => p.active || !required)
        .map((p) => (
          <option key={p.id} value={p.id}>
            {p.id} · {p.name}
          </option>
        ))}
    </select>
  )
}
