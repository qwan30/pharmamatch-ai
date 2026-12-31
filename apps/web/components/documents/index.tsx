"use client"
import { useEffect, useState } from "react"
import Link from "next/link"
import { ArrowUpRight, CheckCircle2, ClipboardCheck, Download, FileText, ShieldAlert, UploadCloud } from "lucide-react"
import { z } from "zod"
import type {
  CapabilityDownload,
  Document,
  DocumentApplyResult,
  DocumentDetail,
  DocumentExtracted,
  DocumentMatches,
  Supplier,
} from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { Badge, Button, Empty, Modal, PageHeader, Search, Status, Tabs } from "@/components/ui"
import { Feedback, Results, send, useDirectory, useList, useResource, useSave } from "@/components/catalog/api"
import { Back, Confirm, Grid } from "@/components/catalog/shared"
import { reason } from "@/components/catalog/reasons"
import { SupplierPortal } from "./portal"
import { UploadModal } from "./upload-modal"
import { ExtractedWorkspace } from "./extracted"
import { MatchesPanel } from "./matches"
import { DECLARED_TYPES, declaredTypeLabel, formatBytes, isDocumentActive } from "./upload"
import "../catalog/catalog.css"
import "./documents.css"

export default function Documents() {
  const { path, w, t } = useApp()
  const [, area, id, extra] = path.split("/")
  if (!id && w.permissions?.includes("portal.submit")) return <SupplierPortal />
  const canRead = !!(w.permissions?.includes("document.read") || w.permissions?.includes("document.upload"))
  if (!canRead) return <Empty title={t("Access restricted", "Không có quyền truy cập")} />
  if (area === "documents" && !extra) {
    if (!id) return <DocumentsInbox />
    if (z.uuid().safeParse(id).success) return <DocumentDetailView id={id} />
  }
  return (
    <Empty title={t("Page not found", "Không tìm thấy trang")}>
      <Link className="link" href="/documents">
        {t("Documents", "Chứng từ")}
      </Link>
    </Empty>
  )
}

function DocumentsInbox() {
  const { t, w, date } = useApp()
  const [uploadOpen, setUploadOpen] = useState(false)
  const [status, setStatus] = useState("")
  const [declaredType, setDeclaredType] = useState("")
  const [supplierId, setSupplierId] = useState("")
  const [searchInput, setSearchInput] = useState("")
  const [q, setQ] = useState("")

  const canUpload = !!w.permissions?.includes("document.upload")
  const hasSuppliers = !!w.permissions?.includes("catalog.read")
  const suppliers = useDirectory<Supplier>("suppliers", {}, hasSuppliers)
  const filters = { status, declaredType, supplierId, q }
  const reset = () => {
    setStatus("")
    setDeclaredType("")
    setSupplierId("")
    setSearchInput("")
    setQ("")
  }

  return (
    <>
      <PageHeader
        title={t("Documents", "Chứng từ")}
        subtitle={t(
          "Upload files into quarantine, inspect scan verdicts and track processing status.",
          "Tải tệp vào vùng cách ly, kiểm tra kết quả quét và theo dõi trạng thái xử lý.",
        )}
      >
        {canUpload && (
          <Button onClick={() => setUploadOpen(true)}>
            <UploadCloud />
            {t("Upload documents", "Tải lên chứng từ")}
          </Button>
        )}
      </PageHeader>

      <Tabs
        value={status}
        onChange={setStatus}
        items={[
          { value: "", label: t("All", "Tất cả") },
          { value: "UPLOADING", label: t("Uploading", "Đang tải lên") },
          { value: "QUARANTINED", label: t("Quarantined", "Cách ly") },
          { value: "QUEUED", label: t("Queued", "Đang chờ") },
          { value: "PROCESSING", label: t("Processing", "Đang xử lý") },
          { value: "QUEUED_FOR_MATCH", label: t("Queued for match", "Chờ đối khớp") },
          { value: "NEEDS_REVIEW", label: t("Needs review", "Cần xem xét") },
          { value: "READY", label: t("Ready", "Sẵn sàng") },
          { value: "REJECTED", label: t("Rejected", "Từ chối") },
          { value: "FAILED", label: t("Failed", "Thất bại") },
          { value: "CANCELLED", label: t("Cancelled", "Đã hủy") },
        ]}
      />

      <form
        className="doc-filters"
        onSubmit={(event) => {
          event.preventDefault()
          setQ(searchInput.trim())
        }}
      >
        <Search
          placeholder={t("Search filename…", "Tìm tên tệp…")}
          value={searchInput}
          onChange={(value) => {
            setSearchInput(value)
            if (!value) setQ("")
          }}
        />
        <select
          aria-label={t("Document type", "Loại chứng từ")}
          value={declaredType}
          onChange={(event) => setDeclaredType(event.target.value)}
        >
          <option value="">{t("All types", "Tất cả loại")}</option>
          {DECLARED_TYPES.map((value) => (
            <option key={value} value={value}>
              {declaredTypeLabel(value, t)}
            </option>
          ))}
        </select>
        {hasSuppliers && (
          <select
            aria-label={t("Supplier", "Nhà cung cấp")}
            value={supplierId}
            onChange={(event) => setSupplierId(event.target.value)}
          >
            <option value="">{t("All suppliers", "Tất cả nhà cung cấp")}</option>
            {suppliers.data?.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        )}
        <Button variant="outline" onClick={() => setQ(searchInput.trim())}>
          {t("Apply", "Lọc")}
        </Button>
      </form>

      <DocumentsTable
        key={JSON.stringify(filters)}
        filters={filters}
        suppliers={suppliers.data ?? []}
        date={date}
        reset={reset}
      />
      {uploadOpen && <UploadModal onClose={() => setUploadOpen(false)} />}
    </>
  )
}

function DocumentsTable({
  filters,
  suppliers,
  date,
  reset,
}: {
  filters: Record<string, string>
  suppliers: Supplier[]
  date: (iso: string) => string
  reset: () => void
}) {
  const { t } = useApp()
  const query = useList<Document>("documents", filters, (state) => {
    const rows = state.state.data?.data ?? []
    return rows.some((row) => isDocumentActive(row.status)) ? 3000 : false
  })
  const hasFilter = Object.values(filters).some(Boolean)

  return (
    <Results query={query}>
      <Grid
        name={t("Documents", "Chứng từ")}
        rows={query.rows}
        identify={(doc) => doc.id}
        columns={[
          [
            t("Document", "Chứng từ"),
            (doc) => (
              <div className="row">
                <FileText size={18} aria-hidden="true" />
                <div>
                  <Link className="link" href={"/documents/" + doc.id}>
                    {doc.filename}
                  </Link>
                  <div className="small muted">
                    {declaredTypeLabel(doc.declaredType, t)} · {formatBytes(doc.sizeBytes)}
                  </div>
                </div>
              </div>
            ),
          ],
          [
            t("Supplier", "Nhà cung cấp"),
            (doc) =>
              doc.supplierId
                ? (suppliers.find((s) => s.id === doc.supplierId)?.name ?? doc.supplierId)
                : "—",
          ],
          [
            t("Status", "Trạng thái"),
            (doc) => (
              <div className="stack">
                <div className="row">
                  <Status value={doc.status} />
                  {doc.duplicateOfId && <Badge tone="warning">{t("Duplicate", "Trùng lặp")}</Badge>}
                </div>
                {doc.rejectionReason && (
                  <div className="small muted">
                    {reason(doc.rejectionReason, t) ?? doc.rejectionReason}
                  </div>
                )}
              </div>
            ),
          ],
          [
            t("MIME & SHA-256", "MIME & SHA-256"),
            (doc) => (
              <>
                <div>{doc.detectedMime || doc.contentType}</div>
                <div className="doc-hash muted" title={doc.sha256 ?? undefined}>
                  {doc.sha256 ? doc.sha256.slice(0, 16) + "…" : "—"}
                </div>
              </>
            ),
          ],
          [t("Uploaded", "Tải lên"), (doc) => date(doc.createdAt)],
          [
            t("Action", "Thao tác"),
            (doc) => (
              <Link className="link row" href={"/documents/" + doc.id}>
                {t("Inspect", "Chi tiết")}
                <ArrowUpRight size={15} />
              </Link>
            ),
          ],
        ]}
        empty={
          <Empty
            title={
              hasFilter
                ? t("No matching documents", "Không tìm thấy chứng từ phù hợp")
                : t("No documents uploaded yet", "Chưa có chứng từ nào được tải lên")
            }
          >
            {hasFilter && (
              <Button variant="outline" onClick={reset}>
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

function stageState(status: string, step: "UPLOADING" | "QUARANTINED" | "QUEUED" | "READY") {
  const order = ["UPLOADING", "QUARANTINED", "QUEUED", "NEEDS_REVIEW", "READY", "APPLIED"]
  if (status === "REJECTED" || status === "FAILED" || status === "CANCELLED") {
    if (step === "UPLOADING") return "done"
    if (step === "QUARANTINED") return status === "REJECTED" ? "error" : "done"
    if (step === "QUEUED" && status === "FAILED") return "error"
    return "pending"
  }
  const currentIdx = order.indexOf(["PROCESSING", "QUEUED_FOR_MATCH"].includes(status) ? "QUEUED" : status)
  const stepIdx = order.indexOf(step)
  if (currentIdx > stepIdx) return "done"
  return currentIdx === stepIdx ? "active" : "pending"
}

function DocumentDetailView({ id }: { id: string }) {
  const {
    t,
    w,
    date,
    session: { tenant: tenantId },
  } = useApp()
  const [previewing, setPreviewing] = useState(false)
  const [previewError, setPreviewError] = useState<unknown>()
  const [applyOpen, setApplyOpen] = useState(false)
  const { save: saveApply, pending: applying, feedback: applyFeedback } = useSave()

  const query = useResource<DocumentDetail>("documents/" + id, {}, true, (state) => {
    const doc = state.state.data?.data.document
    return doc && isDocumentActive(doc.status) ? 3000 : false
  })
  const detail = query.data?.data
  const doc = detail?.document
  const hasExtraction =
    !!doc && ["PROCESSING", "QUEUED_FOR_MATCH", "NEEDS_REVIEW", "READY", "APPLIED"].includes(doc.status)
  const hasMatches =
    !!doc && ["QUEUED_FOR_MATCH", "NEEDS_REVIEW", "READY", "APPLIED"].includes(doc.status)
  const extractedQuery = useResource<DocumentExtracted>("documents/" + id + "/extracted", {}, hasExtraction)
  const matchesQuery = useResource<DocumentMatches>("documents/" + id + "/matches", {}, hasMatches)
  const rowsReady = !!matchesQuery.data?.data.rows.length && !extractedQuery.isLoading
  useEffect(() => {
    if (!rowsReady || !window.location.hash.startsWith("#row-")) return
    const target = document.getElementById(window.location.hash.slice(1))
    target?.focus({ preventScroll: true })
    target?.scrollIntoView({ block: "start" })
  }, [id, rowsReady])
  const canUpload = !!w.permissions?.includes("document.upload")
  const canReview = !!(w.permissions?.includes("review.read") || w.permissions?.includes("review.decide"))
  const canApply = !!w.permissions?.includes("review.apply") && !!doc && doc.status === "READY"
  const canInspectJobs = !!(w.permissions?.includes("job.inspect") || w.permissions?.includes("job.retry"))
  const canPreview = !!doc && !["UPLOADING", "QUARANTINED", "REJECTED"].includes(doc.status)
  const canCancel = canUpload && !!doc && ["UPLOADING", "QUARANTINED", "QUEUED", "PROCESSING"].includes(doc.status)
  const canRetry = canUpload && !!doc && ["FAILED", "QUARANTINED"].includes(doc.status)
  const canRematch = canUpload && !!doc && ["QUEUED_FOR_MATCH", "NEEDS_REVIEW", "READY"].includes(doc.status)

  async function openOriginal() {
    if (!doc || previewing) return
    setPreviewing(true)
    setPreviewError(undefined)
    try {
      const res = await send<CapabilityDownload>("documents/" + doc.id + "/preview-url", tenantId, {
        method: "GET",
      })
      const link = document.createElement("a")
      link.href = "/api/storage/download/" + encodeURIComponent(res.data.token)
      link.download = res.data.filename || doc.filename
      link.rel = "noopener noreferrer"
      link.click()
    } catch (error) {
      setPreviewError(error)
    } finally {
      setPreviewing(false)
    }
  }

  return (
    <>
      <Back href="/documents">{t("Documents", "Chứng từ")}</Back>
      <Results query={query}>
        {detail && doc && (
          <>
            <PageHeader
              title={doc.filename}
              subtitle={
                <span>
                  {doc.id} · {declaredTypeLabel(doc.declaredType, t)} · v{doc.version}{" "}
                  <Status value={doc.status} />
                </span>
              }
            >
              {canReview && doc.status === "NEEDS_REVIEW" && (
                <Button variant="outline" asChild>
                  <Link href={"/review?documentId=" + doc.id}>
                    <ClipboardCheck />
                    {t("Review queue", "Hàng đợi duyệt")}
                  </Link>
                </Button>
              )}
              {canApply && (
                <Button variant="approve" onClick={() => setApplyOpen(true)}>
                  <CheckCircle2 />
                  {t("Apply document", "Áp dụng chứng từ")}
                </Button>
              )}
              {canPreview && (
                <Button variant="outline" disabled={previewing} onClick={() => void openOriginal()}>
                  <Download />
                  {previewing ? t("Preparing…", "Đang chuẩn bị…") : t("Download original", "Tải tệp gốc")}
                </Button>
              )}
              {canCancel && (
                <Confirm
                  label={t("Cancel processing", "Hủy xử lý")}
                  target={doc.filename}
                  path={"documents/" + doc.id + "/cancel"}
                  version={doc.version}
                  description={t(
                    "Cancel active processing and revoke worker leases for this document.",
                    "Hủy quá trình xử lý đang chạy và thu hồi phiên giữ tác vụ của chứng từ này.",
                  )}
                  danger
                  reason
                />
              )}
              {canRetry && (
                <Confirm
                  label={t("Retry scan", "Thử quét lại")}
                  target={doc.filename}
                  path={"documents/" + doc.id + "/retry"}
                  version={doc.version}
                  description={t(
                    "Schedule a fresh quarantine scan or recoverable stage attempt.",
                    "Lên lịch quét cách ly hoặc thử lại bước có thể khôi phục.",
                  )}
                  reason
                />
              )}
              {canRematch && (
                <Confirm
                  label={t("Rematch", "Đối khớp lại")}
                  target={doc.filename}
                  path={"documents/" + doc.id + "/rematch"}
                  version={doc.version}
                  description={t(
                    "Re-run hybrid retrieval and G01–G11 identity gates against current catalog SKU revisions.",
                    "Chạy lại truy hồi lai và các cổng định danh G01–G11 với phiên bản SKU danh mục hiện tại.",
                  )}
                  reason
                />
              )}
            </PageHeader>

            {previewError ? <Feedback error={previewError} /> : null}

            {(doc.status === "REJECTED" || doc.rejectionReason) && (
              <div role="alert" className="notice danger row">
                <ShieldAlert size={18} aria-hidden="true" />
                <div>
                  <strong>{t("Quarantine rejected this file", "Hệ thống cách ly đã từ chối tệp này")}</strong>
                  <div>
                    {doc.rejectionReason
                      ? (reason(doc.rejectionReason, t) ?? doc.rejectionReason) + " (" + doc.rejectionReason + ")"
                      : t("File failed security verification.", "Tệp không đạt kiểm tra bảo mật.")}
                  </div>
                </div>
              </div>
            )}

            {doc.duplicateOfId && (
              <div role="status" className="notice warning between">
                <span>
                  {t(
                    "This file matches the SHA-256 digest of an earlier document.",
                    "Tệp này có mã SHA-256 trùng với chứng từ trước đó.",
                  )}
                </span>
                <Link className="link" href={"/documents/" + doc.duplicateOfId}>
                  {t("Open original document", "Mở chứng từ gốc")}
                </Link>
              </div>
            )}

            <section className="panel stack">
              <h2>{t("Processing pipeline", "Tiến trình xử lý")}</h2>
              <div className="doc-stages">
                {(
                  [
                    ["UPLOADING", t("1. Upload", "1. Tải lên")],
                    ["QUARANTINED", t("2. Quarantine scan", "2. Quét cách ly")],
                    ["QUEUED", t("3. Queue & parse", "3. Hàng đợi & xử lý")],
                    ["READY", t("4. Ready / Applied", "4. Sẵn sàng / Áp dụng")],
                  ] as const
                ).map(([step, label]) => {
                  const state = stageState(doc.status, step)
                  const text = {
                    done: t("Done", "Hoàn tất"),
                    active: t("In progress", "Đang xử lý"),
                    error: t("Failed", "Thất bại"),
                    pending: t("Pending", "Chờ xử lý"),
                  }
                  return (
                    <div key={step} className="doc-stage" data-state={state}>
                      <strong>{label}</strong>
                      <span>{text[state]}</span>
                    </div>
                  )
                })}
              </div>
              <dl className="master-details">
                <div>
                  <dt>{t("Declared MIME", "MIME khai báo")}</dt>
                  <dd>{doc.contentType}</dd>
                </div>
                <div>
                  <dt>{t("Detected MIME", "MIME thực tế")}</dt>
                  <dd>{doc.detectedMime || "—"}</dd>
                </div>
                <div>
                  <dt>{t("File size", "Dung lượng")}</dt>
                  <dd>{formatBytes(doc.sizeBytes)}</dd>
                </div>
                <div>
                  <dt>{t("Pages", "Số trang")}</dt>
                  <dd>{doc.pageCount ?? "—"}</dd>
                </div>
                <div>
                  <dt>{t("Server SHA-256", "SHA-256 máy chủ")}</dt>
                  <dd className="doc-hash">{doc.sha256 || "—"}</dd>
                </div>
                <div>
                  <dt>{t("Updated", "Cập nhật")}</dt>
                  <dd>{date(doc.updatedAt)}</dd>
                </div>
              </dl>
            </section>

            {hasExtraction && extractedQuery.data?.data && (
              <ExtractedWorkspace data={extractedQuery.data.data} />
            )}

            {hasMatches && matchesQuery.data?.data && (
              <MatchesPanel data={matchesQuery.data.data} />
            )}

            <section className="panel stack">
              <h2>{t("Quarantine scan results", "Kết quả quét cách ly")}</h2>
              <Grid
                name={t("Scan results", "Kết quả quét")}
                rows={detail.scanResults}
                identify={(scan) => scan.id}
                columns={[
                  [t("Verdict", "Kết luận"), (scan) => <Status value={scan.verdict} />],
                  [t("Detected MIME", "MIME thực tế"), (scan) => scan.detectedMime],
                  [
                    t("Reasons", "Mã lý do"),
                    (scan) =>
                      scan.reasonCodes.length
                        ? scan.reasonCodes.map((code) => (
                            <div key={code}>
                              {reason(code, t) ?? code} <small className="muted">{code}</small>
                            </div>
                          ))
                        : "—",
                  ],
                  [t("Scanner", "Bộ quét"), (scan) => scan.scannerVersion],
                  [
                    t("Server SHA-256", "SHA-256 máy chủ"),
                    (scan) => (
                      <span className="doc-hash" title={scan.serverSha256}>
                        {scan.serverSha256.slice(0, 16)}…
                      </span>
                    ),
                  ],
                  [t("Recorded", "Thời điểm"), (scan) => date(scan.createdAt)],
                ]}
                empty={
                  <Empty
                    title={t("Scan pending", "Đang chờ kết quả quét")}
                    description={t(
                      "Isolated scanner verdicts appear here once quarantine completes.",
                      "Kết quả quét cách ly sẽ hiển thị tại đây khi hoàn tất.",
                    )}
                  />
                }
              />
            </section>

            <section className="panel stack">
              <h2>{t("Processing jobs", "Tác vụ xử lý")}</h2>
              <Grid
                name={t("Document jobs", "Tác vụ chứng từ")}
                rows={detail.jobs}
                identify={(job) => job.id}
                columns={[
                  [
                    t("Job", "Tác vụ"),
                    (job) =>
                      canInspectJobs ? (
                        <Link className="link" href={"/operations/jobs/" + job.id}>
                          {job.stage}
                        </Link>
                      ) : (
                        job.stage
                      ),
                  ],
                  [t("State", "Trạng thái"), (job) => <Status value={job.state} />],
                  [
                    t("Attempts & fence", "Lần thử & fence"),
                    (job) => `${job.attemptCount} / ${job.maxAttempts} · #${job.fenceToken}`,
                  ],
                  [
                    t("Error", "Lỗi"),
                    (job) =>
                      job.lastErrorCode ? (
                        <>
                          <strong>{job.lastErrorCode}</strong>
                          {job.lastErrorMessage && <div className="small muted">{job.lastErrorMessage}</div>}
                        </>
                      ) : (
                        "—"
                      ),
                  ],
                  [t("Updated", "Cập nhật"), (job) => date(job.updatedAt)],
                ]}
                empty={
                  <Empty title={t("No jobs scheduled yet", "Chưa có tác vụ nào được lên lịch")} />
                }
              />
            </section>
            {applyOpen && (
              <Modal
                open
                onClose={() => !applying && setApplyOpen(false)}
                title={t("Apply document", "Áp dụng chứng từ")}
                description={doc.filename + " · " + declaredTypeLabel(doc.declaredType, t)}
              >
                <form
                  className="stack"
                  onSubmit={async (event) => {
                    event.preventDefault()
                    const fd = new FormData(event.currentTarget)
                    const validFrom = String(fd.get("validFrom") ?? "").trim()
                    const validTo = String(fd.get("validTo") ?? "").trim()
                    const shipping = String(fd.get("shippingVnd") ?? "").trim()
                    const missingTax = String(fd.get("missingTaxBps") ?? "").trim()
                    const leadRaw = String(fd.get("leadDays") ?? "").trim()
                    const warehouseId = String(fd.get("warehouseId") ?? "").trim()
                    const needByDate = String(fd.get("needByDate") ?? "").trim()
                    const poId = String(fd.get("poId") ?? "").trim()
                    const invoiceNo = String(fd.get("invoiceNo") ?? "").trim()
                    const invoiceDate = String(fd.get("invoiceDate") ?? "").trim()
                    const result = await saveApply<DocumentApplyResult>({
                      path: "documents/" + doc.id + "/apply",
                      version: doc.version,
                      body: {
                        reason: String(fd.get("reason") ?? "").trim(),
                        validFrom: validFrom || null,
                        validTo: validTo || null,
                        leadDays: leadRaw ? Number(leadRaw) : null,
                        ...(shipping !== "" && { shippingVnd: shipping }),
                        ...(missingTax !== "" && { missingTaxBps: Number(missingTax) }),
                        warehouseId: warehouseId || null,
                        needByDate: needByDate || null,
                        poId: poId || null,
                        invoiceNo: invoiceNo || null,
                        invoiceDate: invoiceDate || null,
                      },
                    })
                    if (result) {
                      setApplyOpen(false)
                    }
                  }}
                >
                  {doc.declaredType === "SUPPLIER_QUOTE" && (
                    <div className="fields">
                      <label className="field">
                        {t("Valid from (optional)", "Hiệu lực từ (tùy chọn)")}
                        <input type="date" name="validFrom" disabled={applying} />
                      </label>
                      <label className="field">
                        {t("Valid to (optional)", "Hiệu lực đến (tùy chọn)")}
                        <input type="date" name="validTo" disabled={applying} />
                      </label>
                      <label className="field">
                        {t("Lead days (optional)", "Số ngày giao (tùy chọn)")}
                        <input type="number" name="leadDays" min={0} max={365} disabled={applying} />
                      </label>
                      <label className="field">
                        {t("Freight per selected row (VND)", "Phí vận chuyển mỗi dòng được chọn (VND)")}
                        <input name="shippingVnd" inputMode="numeric" pattern="0|[1-9][0-9]{0,18}" disabled={applying} />
                      </label>
                      <label className="field">
                        {t("Tax for rows missing a rate (bps)", "Thuế cho các dòng thiếu thuế suất (điểm cơ bản)")}
                        <input name="missingTaxBps" type="number" min={0} max={10000} disabled={applying} />
                      </label>
                      <p className="small muted">
                        {t(
                          "500 bps = 5%. Enter 0 only if confirmed. Leave unknown terms blank. Orders with a budget require both freight and tax.",
                          "500 điểm cơ bản = 5%. Chỉ nhập 0 khi đã xác nhận. Để trống nếu chưa rõ. Chọn nguồn theo hạn mức cần đủ phí vận chuyển và thuế.",
                        )}
                      </p>
                    </div>
                  )}
                  {doc.declaredType === "PURCHASE_LIST" && (
                    <div className="fields">
                      <label className="field">
                        {t("Warehouse", "Kho nhận hàng")}
                        <select name="warehouseId" required disabled={applying}>
                          {w.warehouses
                            .filter((wh) => wh.active)
                            .map((wh) => (
                              <option key={wh.id} value={wh.id}>
                                {wh.name} ({wh.code})
                              </option>
                            ))}
                        </select>
                      </label>
                      <label className="field">
                        {t("Need-by date (optional)", "Ngày cần hàng (tùy chọn)")}
                        <input type="date" name="needByDate" disabled={applying} />
                      </label>
                    </div>
                  )}
                  {doc.declaredType === "SUPPLIER_INVOICE" && (
                    <div className="fields">
                      <label className="field">
                        {t("Invoice number", "Số hóa đơn")}
                        <input name="invoiceNo" required maxLength={80} disabled={applying} />
                      </label>
                      <label className="field">
                        {t("Invoice date", "Ngày hóa đơn")}
                        <input type="date" name="invoiceDate" required disabled={applying} />
                      </label>
                      <label className="field">
                        {t("Purchase order ID (optional)", "Mã PO liên kết (tùy chọn)")}
                        <input name="poId" maxLength={64} placeholder="UUID" disabled={applying} />
                      </label>
                    </div>
                  )}
                  <label className="field">
                    {t("Reason", "Lý do")}
                    <input name="reason" required maxLength={240} disabled={applying} />
                  </label>
                  {applyFeedback}
                  <div className="actions">
                    <Button variant="outline" disabled={applying} onClick={() => setApplyOpen(false)}>
                      {t("Cancel", "Hủy")}
                    </Button>
                    <Button variant="approve" type="submit" disabled={applying}>
                      {t("Confirm apply", "Xác nhận áp dụng")}
                    </Button>
                  </div>
                </form>
              </Modal>
            )}
          </>
        )}
      </Results>
    </>
  )
}
