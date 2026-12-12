import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { useState } from "react"
import { FileText, UploadCloud, ArrowRight, Download, RefreshCw, ClipboardCheck } from "lucide-react"
import { PageHeader, Button, Status, Search, Tabs, Modal, Badge } from "@/components/ui"
import { useApp } from "@/lib/app"
import { allowed } from "@/lib/navigation"
import type { SourceDoc, DocRow } from "@/lib/model"
import { today } from "../purchasing/calculations"
import { Upload } from "./upload"
import { Back, download, kindName, reasonLabel, statusName, SupplierFilter, Table } from "./shared"
import { activeDoc, csv, kinds, matches, unresolved, resolved } from "./format"

export function Inbox() {
  const { w, t, date, can } = useApp()
  const query = useSearchParams()
  const [upload, setUpload] = useState(query.get("upload") === "1")
  const [search, setSearch] = useState("")
  const [supplier, setSupplier] = useState("")
  const [kind, setKind] = useState("")
  const [status, setStatus] = useState("")
  const rows = w.documents.filter(
    (d) => matches(search, d.name, d.id) && (!supplier || supplier === d.supplier) && (!kind || d.kind === kind),
  )
  const queue = rows.filter((d) => d.status === "NEEDS_REVIEW")
  const statuses = ["", ...new Set(w.documents.map((d) => d.status))]
  return (
    <>
      <PageHeader
        title={t("Documents", "Chứng từ")}
        subtitle={t(
          "Inspect source files, resolve exceptions and apply verified rows.",
          "Kiểm tra tệp nguồn, xử lý ngoại lệ và áp dụng dòng đã xác minh.",
        )}
      >
        {can("Buyer", "Reviewer", "Catalog") && (
          <Button variant="outline" asChild>
            <Link href="/review">
              <ClipboardCheck />
              {t("Review queue", "Hàng đợi duyệt")} (
              {queue.reduce((n, d) => n + d.rows.filter(unresolved).length, 0)})
            </Link>
          </Button>
        )}
        <Button onClick={() => setUpload(true)}>
          <UploadCloud />
          {t("Upload documents", "Tải chứng từ lên")}
        </Button>
      </PageHeader>
      <section className="panel stack">
        <Tabs
          value={status}
          onChange={setStatus}
          items={statuses.map((value) => ({
            value,
            label: value ? statusName(t, value) : t("All", "Tất cả"),
            count: rows.filter((d) => !value || value === d.status).length,
          }))}
        />
        <div className="toolbar">
          <Search
            value={search}
            onChange={setSearch}
            placeholder={t("Find a file or document ID", "Tìm tệp hoặc mã chứng từ")}
          />
          <select
            aria-label={t("Document type", "Loại chứng từ")}
            value={kind}
            onChange={(e) => setKind(e.target.value)}
          >
            <option value="">{t("All types", "Tất cả loại")}</option>
            {kinds.map((k) => (
              <option key={k} value={k}>
                {kindName(t, k)}
              </option>
            ))}
          </select>
          <SupplierFilter value={supplier} onChange={setSupplier} />
        </div>
        <Table
          rows={rows.filter((d) => !status || d.status === status)}
          head={
            <>
              <th>{t("Source file", "Tệp nguồn")}</th>
              <th>{t("Supplier", "Nhà cung cấp")}</th>
              <th>{t("Status", "Trạng thái")}</th>
              <th>{t("Usable rows", "Dòng hợp lệ")}</th>
              <th>{t("Uploaded", "Tải lên")}</th>
              <th>{t("Action", "Thao tác")}</th>
            </>
          }
          render={(d) => (
            <tr key={d.id}>
              <td>
                <div className="row">
                  <span className="rec-icon">
                    <FileText size={19} />
                  </span>
                  <div>
                    <Link className="link rec-name" href={"/documents/" + d.id}>
                      {d.name}
                    </Link>
                    <div className="small muted">
                      {d.id} · {kindName(t, d.kind)}
                    </div>
                  </div>
                </div>
              </td>
              <td>{w.suppliers.find((s) => s.id === d.supplier)?.name ?? "—"}</td>
              <td>
                <Status value={d.status} />
              </td>
              <td>
                {activeDoc(d) || d.status === "APPLIED"
                  ? d.rows.filter(resolved).length + " / " + d.rows.length
                  : "—"}
              </td>
              <td>{date(d.created)}</td>
              <td>
                {d.status === "NEEDS_REVIEW" && can("Buyer", "Reviewer", "Catalog") ? (
                  <Button asChild size="sm" variant="outline">
                    <Link href={"/documents/" + d.id + "/review"}>
                      {t("Review", "Xem xét")}
                      <ArrowRight />
                    </Link>
                  </Button>
                ) : (
                  <Link className="link" href={"/documents/" + d.id}>
                    {t("Open", "Mở")}
                  </Link>
                )}
              </td>
            </tr>
          )}
        />
      </section>
      {upload && <Upload onClose={() => setUpload(false)} />}
    </>
  )
}
export function Summary({ doc }: { doc: SourceDoc }) {
  const { t } = useApp()
  const excluded = doc.rows.filter((r) => r.status === "EXCLUDED")
  return (
    <div className="row small">
      <Badge tone="success">
        {doc.rows.filter(resolved).length} {t("usable", "hợp lệ")}
      </Badge>
      <Badge tone={doc.rows.some(unresolved) ? "warning" : "neutral"}>
        {doc.rows.filter(unresolved).length} {t("unresolved", "chưa xử lý")}
      </Badge>
      <Badge>
        {excluded.length} {t("excluded", "đã loại")}
        {excluded.length > 0 &&
          " · " + excluded.reduce((sum, r) => sum + (r.quantity ?? 0), 0) + " " + t("packs", "hộp")}
      </Badge>
    </div>
  )
}
export function Apply({ doc }: { doc: SourceDoc }) {
  const { w, t, act, pending, go, can, money, actor } = useApp()
  const [open, setOpen] = useState(false)
  const rows = doc.rows.filter(resolved)
  const quote = doc.kind === "SUPPLIER_QUOTE"
  const list = doc.kind === "PURCHASE_LIST"
  const label = quote
    ? t("Create offers", "Tạo báo giá")
    : list
      ? t("Create purchase request", "Tạo yêu cầu mua")
      : t("Create invoice draft", "Tạo hóa đơn nháp")
  const orders = w.orders.filter(
    (o) =>
      o.supplier === doc.supplier &&
      ["DISPATCHED", "PARTIALLY_RECEIVED", "RECEIVED"].includes(o.status) &&
      rows.every((r) => o.lines.some((l) => l.sku === r.sku)),
  )
  if (doc.target && !allowed(actor, doc.target.split("?")[0])) return null
  if (doc.target)
    return (
      <Button asChild>
        <Link href={doc.target}>
          {t("View result", "Xem kết quả")}
          <ArrowRight />
        </Link>
      </Button>
    )
  if (!activeDoc(doc) || !(quote ? can("Buyer", "Admin") : list ? can("Buyer") : can("Finance"))) return null
  return (
    <>
      <Button disabled={doc.status !== "READY" || !rows.length || pending} onClick={() => setOpen(true)}>
        {label}
        <ArrowRight />
      </Button>
      {open && (
        <Modal open title={label} onClose={() => setOpen(false)} description={doc.name}>
          <form
            className="stack"
            onSubmit={async (event) => {
              event.preventDefault()
              const data = new FormData(event.currentTarget)
              const body = Object.fromEntries(data)
              const result = await act("records.apply", {
                ...body,
                id: doc.id,
                ...(quote ? { moq: Number(body.moq), days: Number(body.days) } : {}),
              })
              if (result?.href) {
                setOpen(false)
                go(result.href)
              }
            }}
          >
            <Summary doc={doc} />
            <div className="rec-files">
              {rows.map((r) => (
                <div className="between" key={r.id}>
                  <strong>{r.sku}</strong>
                  <span>
                    {r.quantity} {t("packs", "hộp")} {r.price !== null && !list ? " × " + money(r.price) : ""}
                  </span>
                </div>
              ))}
            </div>
            {quote ? (
              <>
                <p className="notice">
                  {t(
                    "Quoted packs become available quantities. Prices are net VND per pack, plus 5% tax.",
                    "Số hộp trong báo giá là số lượng có sẵn. Giá tính bằng VND/hộp, cộng thuế 5%.",
                  )}
                </p>
                <div className="fields">
                  <label className="field">
                    {t("Minimum packs", "Số hộp tối thiểu")}
                    <input
                      type="number"
                      name="moq"
                      min={1}
                      max={Math.min(...rows.map((r) => r.quantity!))}
                      defaultValue={1}
                      required
                    />
                  </label>
                  <label className="field">
                    {t("Lead time (days)", "Giao hàng (ngày)")}
                    <input type="number" name="days" min={0} max={365} required />
                  </label>
                </div>
                <label className="field">
                  {t("Valid through", "Hiệu lực đến")}
                  <input type="date" name="until" min={today()} required />
                </label>
              </>
            ) : list ? (
              <label className="field">
                {t("Warehouse", "Kho")}
                <select name="warehouse" required>
                  {w.warehouses
                    .filter((a) => a.active)
                    .map((a) => (
                      <option value={a.id} key={a.id}>
                        {a.name}
                      </option>
                    ))}
                </select>
              </label>
            ) : (
              <>
                <label className="field">
                  {t("Invoice number", "Số hóa đơn")}
                  <input name="number" required maxLength={160} />
                </label>
                <label className="field">
                  {t("Purchase order", "Đơn mua hàng")}
                  <select name="order" required>
                    <option value="">{t("Select matching order", "Chọn đơn phù hợp")}</option>
                    {orders.map((o) => (
                      <option value={o.id} key={o.id}>
                        {o.id} · {o.title}
                      </option>
                    ))}
                  </select>
                </label>
                {(!orders.length || rows.length !== 1) && (
                  <p className="notice warning">
                    {t(
                      "A single SKU and a dispatched or received order from this supplier are required.",
                      "Cần một SKU và đơn đã gửi hoặc nhận từ nhà cung cấp này.",
                    )}
                  </p>
                )}
              </>
            )}
            <div className="actions">
              <Button variant="outline" onClick={() => setOpen(false)}>
                {t("Cancel", "Hủy")}
              </Button>
              <Button
                type="submit"
                disabled={pending || (!quote && !list && (rows.length !== 1 || !orders.length))}
              >
                {label}
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}
export function Details({ doc }: { doc: SourceDoc }) {
  const { w, t, can, date, money, act, pending } = useApp()
  const [filter, setFilter] = useState("")
  const [selected, setSelected] = useState<DocRow>()
  const retryable = doc.status === "FAILED" || doc.status === "QUEUED"
  const visible = activeDoc(doc) || doc.status === "APPLIED"
  const canReview = can("Buyer", "Reviewer", "Catalog") && activeDoc(doc)
  const href = "/documents/" + doc.id + "/review"
  const exportCsv = () =>
    download(
      doc.id + ".csv",
      csv([
        ["original", "product", "quantity", "price", "sku", "revision", "status", "source", "reason"],
        ...doc.rows.map((r) => [
          r.original,
          r.raw,
          r.quantity,
          r.price,
          r.sku,
          r.skuVersion,
          r.status,
          r.source,
          r.reason,
        ]),
      ]),
    )
  return (
    <>
      <Back href="/documents">{t("Documents", "Chứng từ")}</Back>
      <PageHeader
        title={doc.name}
        subtitle={[doc.id, kindName(t, doc.kind), w.suppliers.find((s) => s.id === doc.supplier)?.name]
          .filter(Boolean)
          .join(" · ")}
      >
        {visible && (
          <Button variant="outline" onClick={exportCsv}>
            <Download />
            {t("Export CSV", "Xuất CSV")}
          </Button>
        )}
        {canReview && (
          <Button variant={doc.status === "READY" ? "outline" : "primary"} asChild>
            <Link href={href}>
              <ClipboardCheck />
              {t("Review rows", "Xem xét dòng")}
            </Link>
          </Button>
        )}
        {retryable && can("Admin", "Operator") && (
          <>
            <Button disabled={pending} variant="outline" onClick={() => void act("records.cancel", { id: doc.id })}>
              {t("Cancel", "Hủy")}
            </Button>
            <Button disabled={pending} onClick={() => void act("records.retry", { id: doc.id })}>
              <RefreshCw />
              {t("Retry", "Thử lại")}
            </Button>
          </>
        )}
      </PageHeader>
      <section className="panel stack">
        <div className="between">
          <div className="row">
            <Status value={doc.status} />
            <span className="muted small">
              {t("Run", "Lần chạy")} {doc.run} · {date(doc.created)}
            </span>
          </div>
          {visible && <Summary doc={doc} />}
        </div>
        {doc.issue && <p className="notice danger">{reasonLabel(t, doc.issue)}</p>}
        <details className="rec-history">
          <summary>{t("Source & activity", "Nguồn và hoạt động")}</summary>
          <p>
            {doc.name} · SHA-256 · <code>{doc.hash}</code>
          </p>
          <div>
            {date(doc.created)} · {t("Imported", "Đã nhập")} · {doc.id}
          </div>
          {doc.rows.flatMap((r) =>
            r.notes.map((note, i) => (
              <div key={r.id + "-" + i}>
                #{r.id} · {note}
              </div>
            )),
          )}
          {w.audit
            .filter((a) => a.target === doc.id)
            .map((a) => (
              <div key={a.id}>
                {date(a.time)} · {a.action} · {a.actor}
              </div>
            ))}
        </details>
      </section>
      {visible && (
        <section className="panel stack">
          <div className="between">
            <h2>{t("Extracted rows", "Dòng đã trích xuất")}</h2>
            <select
              aria-label={t("Decision", "Quyết định")}
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              <option value="">{t("All decisions", "Tất cả quyết định")}</option>
              {[...new Set(doc.rows.map((r) => r.status))].map((s) => (
                <option key={s} value={s}>
                  {statusName(t, s)}
                </option>
              ))}
            </select>
          </div>
          <Table
            rows={doc.rows.filter((r) => !filter || filter === r.status)}
            head={
              <>
                <th>{t("Source row", "Dòng nguồn")}</th>
                <th className="numeric">{t("Packs", "Hộp")}</th>
                <th className="numeric">{t("Net per pack", "Giá mỗi hộp")}</th>
                <th>SKU</th>
                <th>{t("Decision", "Quyết định")}</th>
                <th>{t("Action", "Thao tác")}</th>
              </>
            }
            render={(r) => (
              <tr key={r.id}>
                <td>
                  <button className="link rec-name" onClick={() => setSelected(r)}>
                    {r.raw}
                  </button>
                  <div className="small muted">
                    #{r.id} · {r.source}
                  </div>
                </td>
                <td className="numeric">{r.quantity ?? "—"}</td>
                <td className="numeric">{r.price === null ? "—" : money(r.price)}</td>
                <td>
                  {r.sku ? (
                    <Link className="link" href={"/catalog/" + r.sku}>
                      {r.sku} · v{r.skuVersion}
                    </Link>
                  ) : (
                    "—"
                  )}
                </td>
                <td>
                  <Status value={r.status} />
                  <div className="small muted">{reasonLabel(t, r.reason)}</div>
                </td>
                <td>
                  {canReview ? (
                    <Link className="link" href={href + "?row=" + r.id}>
                      {t("Inspect", "Kiểm tra")}
                    </Link>
                  ) : (
                    <Button size="sm" variant="outline" onClick={() => setSelected(r)}>
                      {t("Evidence", "Bằng chứng")}
                    </Button>
                  )}
                </td>
              </tr>
            )}
          />
          {doc.status === "READY" && !doc.rows.some(resolved) && (
            <p className="notice warning">
              {t(
                "Every row is excluded. Reopen a row to proceed.",
                "Tất cả các dòng đã bị loại. Mở lại dòng để tiếp tục.",
              )}
            </p>
          )}
          <div className="between">
            <span className="small muted">
              {t(
                "Only verified, non-excluded rows can be applied.",
                "Chỉ áp dụng các dòng đã xác minh và chưa bị loại.",
              )}
            </span>
            <Apply doc={doc} />
          </div>
        </section>
      )}
      {selected && (
        <Modal
          open
          title={t("Source evidence", "Bằng chứng nguồn")}
          onClose={() => setSelected(undefined)}
          description={doc.name + " · " + selected.source}
        >
          <p className="rec-source">{selected.original}</p>
          {selected.evidence && <p className="rec-source">{Object.values(selected.evidence).join(" · ")}</p>}
        </Modal>
      )}
    </>
  )
}
