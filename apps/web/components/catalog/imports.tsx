import { useEffect, useState } from "react"
import Link from "next/link"
import { Download, Upload } from "lucide-react"
import type { CatalogExport, CatalogImport, ImportRow } from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { Button, Modal, PageHeader, Status, Tabs } from "@/components/ui"
import { Results, useResource, useSave } from "./api"
import { Grid, Back } from "./shared"
import { reason } from "./reasons"

export function selectedForCommit(rows: ImportRow[], selection: number[], resume: boolean) {
  const selected = new Set(selection)
  return rows
    .filter(
      (r) =>
        (r.status === "VALID" || r.status === "WARNING") &&
        (resume ? r.outcome !== "EXCLUDED" : selected.has(r.rowNumber)),
    )
    .map((r) => r.rowNumber)
}
function download(csv: string, name: string) {
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }))
  const link = document.createElement("a")
  link.href = url
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
export function FileActions({ filters }: { filters: Record<string, string> }) {
  const { t, w } = useApp()
  const [upload, show] = useState(false)
  const [id, setId] = useState("")
  const { pending, save, feedback } = useSave()
  const unsupported = Object.keys(filters).some((k) => filters[k] && !["status", "q"].includes(k))
  return (
    <>
      <Button
        variant="outline"
        disabled={pending}
        onClick={async () => {
          const result = await save<CatalogExport>({
            path: "catalog/exports",
            body: {
              q: filters.q || undefined,
              status: filters.status || undefined,
            },
          })
          if (result) setId(result.id)
        }}
      >
        <Download />
        {t("Export CSV", "Xuất CSV")}
      </Button>
      {unsupported && (
        <small className="muted">
          {t("Export uses search and status only.", "Chỉ áp dụng tìm kiếm và trạng thái khi xuất.")}
        </small>
      )}
      {id && <ExportStatus id={id} close={() => setId("")} />}
      {feedback}
      {w.permissions?.includes("catalog.write") && (
        <Button variant="outline" onClick={() => show(true)}>
          <Upload />
          {t("Import file", "Nhập tệp")}
        </Button>
      )}
      {upload && <UploadFile close={() => show(false)} />}
    </>
  )
}
function ExportStatus({ id, close }: { id: string; close: () => void }) {
  const { t } = useApp()
  const job = useResource<CatalogExport>("catalog/exports/" + id)
  const { refetch, dataUpdatedAt, data } = job
  const waiting = data?.data.status === "QUEUED"
  useEffect(() => {
    if (!waiting) return
    const timer = setTimeout(() => void refetch(), 2000)
    return () => clearTimeout(timer)
  }, [waiting, refetch, dataUpdatedAt])
  return (
    <Modal open title={t("Catalog export", "Xuất danh mục")} onClose={close}>
      <Results query={job}>
        {waiting ? (
          <p role="status">{t("Preparing your CSV…", "Đang tạo tệp CSV…")}</p>
        ) : data?.data.status === "READY" && data.data.csv !== undefined ? (
          <Button
            onClick={() => {
              download(data.data.csv ?? "", "catalog.csv")
              close()
            }}
          >
            <Download />
            {t("Download CSV", "Tải CSV")}
          </Button>
        ) : (
          <p role="alert">
            {t("Export unavailable. Create a new export.", "Không thể tải tệp. Hãy xuất lại.")}
          </p>
        )}
      </Results>
    </Modal>
  )
}

const template =
  "skuCode,brand,genericName,familyCode,manufacturerCode,dosageForm,route,releaseType,provenance,status,components,pack,identifiers\r\n"
function UploadFile({ close }: { close: () => void }) {
  const { t, go } = useApp()
  const { save, pending, feedback } = useSave()
  const [reading, setReading] = useState(false)
  const [uploaded, setUploaded] = useState<CatalogImport>()
  const [error, warn] = useState("")
  const busy = reading || pending
  return (
    <Modal open title={t("Import products", "Nhập sản phẩm")} onClose={() => !busy && close()}>
      <form
        className="stack"
        onSubmit={async (event) => {
          event.preventDefault()
          const file = new FormData(event.currentTarget).get("file")
          if (
            !(file instanceof File) ||
            !file.size ||
            file.size > 2 * 1024 * 1024 ||
            !/[.](csv|xlsx)$/i.test(file.name)
          ) {
            warn(t("Choose a CSV or XLSX file up to 2 MiB.", "Chọn tệp CSV hoặc XLSX tối đa 2 MiB."))
            return
          }
          warn("")
          setReading(true)
          try {
            const contentBase64 = await new Promise<string>((resolve, reject) => {
              const reader = new FileReader()
              reader.onerror = () => reject(reader.error)
              reader.onload = () => resolve(String(reader.result).split(",")[1] ?? "")
              reader.readAsDataURL(file)
            })
            const batch =
              uploaded ??
              (await save<CatalogImport>({
                path: "catalog/imports",
                body: {
                  filename: file.name,
                  mappingVersion: "v1",
                  contentBase64,
                },
              }))
            if (batch) {
              setUploaded(batch)
              const preview = await save<CatalogImport>({
                path: "catalog/imports/" + batch.id + "/finalize",
                version: batch.version,
                body: {},
              })
              if (preview) go("/catalog/imports/" + batch.id)
            }
          } catch {
            warn(t("Could not read the selected file.", "Không thể đọc tệp đã chọn."))
          } finally {
            setReading(false)
          }
        }}
      >
        <label className="master-file">
          {t("CSV or XLSX file · 2 MiB maximum", "Tệp CSV hoặc XLSX · Tối đa 2 MiB")}
          <input
            onChange={() => {
              setUploaded(undefined)
              warn("")
            }}
            name="file"
            type="file"
            accept=".csv,.xlsx"
            required
          />
        </label>
        <p className="small muted">
          {t(
            "Use template v1. Enter components, pack and identifiers as JSON. Review rows before importing.",
            "Dùng mẫu v1. Nhập components, pack và identifiers theo định dạng JSON. Kiểm tra từng dòng trước khi nhập.",
          )}
        </p>
        {error && (
          <p className="notice danger" role="alert">
            {error}
          </p>
        )}
        {feedback}
        <div className="between">
          <Button variant="outline" onClick={() => download(template, "catalog-template.csv")}>
            {t("Download template", "Tải mẫu")}
          </Button>
          <Button type="submit" disabled={busy}>
            {busy ? t("Validating…", "Đang kiểm tra…") : t("Preview import", "Xem trước")}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
export function ImportView({ id }: { id: string }) {
  const { t } = useApp()
  const query = useResource<CatalogImport>("catalog/imports/" + id)
  const batch = query.data?.data
  return (
    <>
      <Back href="/catalog">{t("Products & SKUs", "Sản phẩm & SKU")}</Back>
      <Results query={query}>{batch && <ImportRows batch={batch} key={batch.version} />}</Results>
    </>
  )
}
function ImportRows({ batch }: { batch: CatalogImport }) {
  const { t, notify } = useApp()
  const { save, pending, feedback } = useSave()
  const [selection, set] = useState<number[]>([])
  const [filter, group] = useState("")
  const [open, show] = useState(false)
  const { summary, rows, status, filename, version } = batch
  const resume = status === "PARTIALLY_COMMITTED"
  const preview = status === "PREVIEW"
  const selectedRows = selectedForCommit(rows, selection, resume)
  const checked = new Set(selectedRows)
  const valid = rows.filter((row) => row.status === "VALID").map((row) => row.rowNumber)
  const path = "catalog/imports/" + batch.id
  return (
    <>
      <PageHeader
        title={t("Catalog import", "Nhập danh mục")}
        subtitle={filename + " · " + batch.mappingVersion}
      >
        <Status value={status} />
      </PageHeader>
      {status === "UPLOADED" ? (
        <Button disabled={pending} onClick={() => void save({ path: path + "/finalize", version, body: {} })}>
          {t("Preview import", "Xem trước")}
        </Button>
      ) : (
        <>
          <div className="master-summary row numeric">
            <span>
              {t("Committed", "Đã nhập")} <strong>{summary.committed}</strong>
            </span>
            <span>
              {t("Unchanged", "Không thay đổi")} <strong>{summary.unchanged}</strong>
            </span>
            <span>
              {t("Excluded", "Đã loại")} <strong>{summary.excluded}</strong>
            </span>
            <span>
              {t("Conflicts", "Xung đột")} <strong>{summary.conflict}</strong>
            </span>
            <span>
              {t("Pending", "Đang chờ")} <strong>{summary.pending}</strong>
            </span>
          </div>
          <Tabs
            value={filter}
            onChange={group}
            items={[
              { value: "", label: t("All", "Tất cả"), count: rows.length },
              {
                value: "VALID",
                label: t("Valid", "Hợp lệ"),
                count: summary.valid,
              },
              {
                value: "WARNING",
                label: t("Warning", "Cảnh báo"),
                count: summary.warning,
              },
              {
                value: "INVALID",
                label: t("Invalid", "Không hợp lệ"),
                count: summary.invalid,
              },
            ]}
          />
          {preview && (
            <div className="between">
              <div className="row">
                <Button variant="outline" onClick={() => set(valid)}>
                  {t("Select valid rows", "Chọn dòng hợp lệ")}
                </Button>
                <Button variant="ghost" onClick={() => set([])}>
                  {t("Clear selection", "Bỏ chọn")}
                </Button>
              </div>
              <span>
                {selectedRows.length} {t("selected", "đã chọn")}
              </span>
            </div>
          )}
          <Grid
            name={t("Import results", "Kết quả nhập")}
            rows={rows.filter((r) => !filter || r.status === filter)}
            identify={(r) => r.rowNumber}
            columns={[
              [
                t("Row", "Dòng"),
                (r) =>
                  preview ? (
                    <label className="row">
                      <input
                        type="checkbox"
                        aria-label={t("Row", "Dòng") + " " + r.rowNumber}
                        checked={checked.has(r.rowNumber)}
                        disabled={!["VALID", "WARNING"].includes(r.status)}
                        onChange={(e) =>
                          set(
                            e.target.checked
                              ? [...selection, r.rowNumber]
                              : selection.filter((n) => n !== r.rowNumber),
                          )
                        }
                      />
                      {r.rowNumber}
                    </label>
                  ) : (
                    r.rowNumber
                  ),
              ],
              [
                "SKU",
                (r) =>
                  r.skuId ? (
                    <Link className="link" href={"/catalog/" + r.skuId}>
                      {r.code}
                    </Link>
                  ) : (
                    r.code || "—"
                  ),
              ],
              [t("Validation", "Kiểm tra"), (r) => <Status value={r.status} />],
              [
                t("Issues", "Vấn đề"),
                (r) =>
                  r.issues?.length
                    ? r.issues.map((issue) => (
                        <div key={issue}>
                          {reason(issue, t)} <small className="muted">{issue}</small>
                        </div>
                      ))
                    : "—",
              ],
              [t("Outcome", "Kết quả"), (r) => <Status value={r.outcome} />],
            ]}
          />
          {resume && (
            <p role="status" className="notice warning">
              {t(
                "Your selection is saved. Resume to process the remaining rows.",
                "Đã lưu lựa chọn. Tiếp tục để xử lý các dòng còn lại.",
              )}
            </p>
          )}
          {(preview || resume) && (
            <div className="actions">
              <Button disabled={!selectedRows.length} onClick={() => show(true)}>
                {resume
                  ? t("Resume import", "Tiếp tục nhập")
                  : t("Commit selected rows", "Nhập dòng đã chọn")}
              </Button>
            </div>
          )}
        </>
      )}
      {!open && feedback}
      <Modal
        open={open}
        onClose={() => !pending && show(false)}
        title={t("Review import", "Kiểm tra lô nhập")}
      >
        <form
          className="stack"
          onSubmit={async (e) => {
            e.preventDefault()
            const chunkSize = Number(new FormData(e.currentTarget).get("chunkSize"))
            const result = await save<CatalogImport>({
              path: path + "/commit",
              version,
              body: { selectedRows, chunkSize },
            })
            if (result) {
              show(false)
              notify(
                result.status === "COMMITTED"
                  ? t("Import complete", "Hoàn tất nhập")
                  : t("Batch saved", "Đã lưu lô"),
              )
            }
          }}
        >
          <strong>{filename}</strong>
          <p>
            {resume ? t("Rows remaining", "Dòng còn lại") : t("Selected rows", "Dòng được chọn")} ·{" "}
            {resume ? summary.pending : selectedRows.length}
          </p>
          <p>
            {t("Rows excluded from import", "Dòng không nhập")} · {rows.length - selectedRows.length}
          </p>
          <label className="field">
            {t("Rows per batch", "Số dòng mỗi lô")}
            <input type="number" name="chunkSize" min={1} max={100} defaultValue={50} required />
          </label>
          {feedback}
          <div className="actions">
            <Button variant="outline" disabled={pending} onClick={() => show(false)}>
              {t("Cancel", "Hủy")}
            </Button>
            <Button type="submit" disabled={pending}>
              {t("Confirm import", "Xác nhận nhập")}
            </Button>
          </div>
        </form>
      </Modal>
    </>
  )
}
