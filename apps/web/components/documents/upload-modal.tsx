"use client"
import { useState } from "react"
import Link from "next/link"
import { useQueryClient } from "@tanstack/react-query"
import { CloudUpload, RefreshCw, X } from "lucide-react"
import type { DocumentFinalizeResult, DocumentUploadInit, Supplier } from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { tenantQueryKey } from "@/lib/query/keys"
import { Badge, Button, Modal } from "@/components/ui"
import { Problem, send, useDirectory } from "@/components/catalog/api"
import { reason } from "@/components/catalog/reasons"
import {
  DECLARED_TYPES,
  MAX_BATCH_FILES,
  MAX_FILE_BYTES,
  declaredTypeLabel,
  formatBytes,
  resolveContentType,
  sha256Hex,
  type DeclaredType,
} from "./upload"

type ItemState =
  | "ready"
  | "invalid"
  | "initializing"
  | "uploading"
  | "finalizing"
  | "quarantined"
  | "duplicate"
  | "failed"

type UploadItem = {
  id: string
  file: File
  contentType: string | null
  state: ItemState
  documentId?: string
  documentVersion?: number
  duplicateOfId?: string | null
  sha256?: string | null
  errorCode?: string
}

export function UploadModal({ onClose }: { onClose: () => void }) {
  const {
    t,
    w,
    notify,
    session: { tenant: tenantId, csrf },
  } = useApp()
  const queryClient = useQueryClient()
  const hasSuppliers = !!w.permissions?.includes("catalog.read")
  const suppliers = useDirectory<Supplier>("suppliers", {}, hasSuppliers)

  const [declaredType, setDeclaredType] = useState<DeclaredType>("SUPPLIER_QUOTE")
  const [supplierId, setSupplierId] = useState("")
  const [items, setItems] = useState<UploadItem[]>([])
  const [running, setRunning] = useState(false)
  const [batchWarning, setBatchWarning] = useState("")

  function addFiles(list: FileList | null) {
    if (!list || running) return
    setBatchWarning("")
    const incoming = Array.from(list)
    if (items.length + incoming.length > MAX_BATCH_FILES) {
      setBatchWarning(
        t(
          `Up to ${MAX_BATCH_FILES} files per batch are allowed.`,
          `Tối đa ${MAX_BATCH_FILES} tệp trong mỗi lượt tải lên.`,
        ),
      )
      return
    }
    const next: UploadItem[] = incoming.map((file) => {
      const contentType = resolveContentType(file)
      const valid = !!contentType && file.size > 0 && file.size <= MAX_FILE_BYTES
      return {
        id: crypto.randomUUID(),
        file,
        contentType,
        state: valid ? "ready" : "invalid",
        errorCode: !contentType
          ? "FILE_INVALID"
          : file.size === 0
            ? "FILE_INVALID"
            : file.size > MAX_FILE_BYTES
              ? "LIMIT_EXCEEDED"
              : undefined,
      }
    })
    setItems((prev) => [...prev, ...next])
  }

  function updateItem(id: string, patch: Partial<UploadItem>) {
    setItems((prev) => prev.map((item) => (item.id === id ? { ...item, ...patch } : item)))
  }

  async function processOne(item: UploadItem, allowDuplicate = false): Promise<ItemState> {
    if (!item.contentType) return "invalid"
    updateItem(item.id, { state: "initializing", errorCode: undefined })
    try {
      const digest = item.sha256 ?? (await sha256Hex(item.file))
      let docId = item.documentId
      let docVersion = item.documentVersion

      if (!docId || !docVersion || !allowDuplicate) {
        const initRes = await send<DocumentUploadInit>("documents/upload-url", tenantId, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": csrf,
            "Idempotency-Key": crypto.randomUUID(),
          },
          body: JSON.stringify({
            filename: item.file.name,
            contentType: item.contentType,
            sizeBytes: item.file.size,
            declaredType,
            supplierId: supplierId || null,
            clientSha256: digest,
          }),
        })
        const init = initRes.data
        docId = init.document.id
        docVersion = init.document.version
        updateItem(item.id, {
          state: "uploading",
          documentId: docId,
          documentVersion: docVersion,
          sha256: digest,
        })

        const uploadHeaders: Record<string, string> = {
          "Content-Type":
            typeof init.upload.requiredHeaders?.["Content-Type"] === "string"
              ? init.upload.requiredHeaders["Content-Type"]
              : item.contentType,
          "X-Tenant": tenantId,
          "X-CSRF-Token": csrf,
          "Idempotency-Key": crypto.randomUUID(),
        }
        const putRes = await fetch("/api/storage/upload/" + encodeURIComponent(init.upload.token), {
          method: "PUT",
          headers: uploadHeaders,
          body: item.file,
          cache: "no-store",
          redirect: "error",
        })
        if (putRes.status === 401) {
          location.reload()
          return "failed"
        }
        const putBody = await putRes.json().catch(() => ({ code: "UNAVAILABLE" }))
        if (!putRes.ok) throw new Problem(putRes.status, putBody.code ?? "UPLOAD_FAILED")
      }

      updateItem(item.id, { state: "finalizing" })
      const finalized = await send<DocumentFinalizeResult>("documents/" + docId + "/finalize", tenantId, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": csrf,
          "Idempotency-Key": crypto.randomUUID(),
          "If-Match": '"' + docVersion + '"',
        },
        body: JSON.stringify({
          sha256: digest,
          allowDuplicate,
        }),
      })
      const result = finalized.data
      const nextState: ItemState = result.duplicateOfId && !allowDuplicate ? "duplicate" : "quarantined"
      updateItem(item.id, {
        state: nextState,
        documentId: result.document.id,
        documentVersion: result.document.version,
        duplicateOfId: result.duplicateOfId,
      })
      return nextState
    } catch (error) {
      const code = error instanceof Problem ? error.message : "NETWORK"
      const failState: ItemState = code === "DUPLICATE_DOCUMENT" ? "duplicate" : "failed"
      updateItem(item.id, {
        state: failState,
        errorCode: code,
      })
      return failState
    }
  }

  async function runBatch() {
    const pending = items.filter((item) => item.state === "ready" || item.state === "failed")
    if (!pending.length || running) return
    setRunning(true)
    try {
      const outcomes: ItemState[] = []
      for (const item of pending) {
        outcomes.push(await processOne(item, false))
      }
      await queryClient.invalidateQueries({
        queryKey: tenantQueryKey(tenantId, "master"),
        predicate: ({ queryKey }) => {
          const url = String(queryKey.at(-1))
          return url.startsWith("documents") || url.startsWith("jobs")
        },
      })
      notify(t("Upload batch processed.", "Đã xử lý lượt tải lên."))
      const batchIds = new Set(pending.map((p) => p.id))
      const othersClean = items.every((i) => batchIds.has(i.id) || i.state === "quarantined")
      if (othersClean && outcomes.every((state) => state === "quarantined")) {
        onClose()
      }
    } finally {
      setRunning(false)
    }
  }

  async function confirmDuplicate(item: UploadItem) {
    if (running) return
    setRunning(true)
    try {
      await processOne(item, true)
      await queryClient.invalidateQueries({
        queryKey: tenantQueryKey(tenantId, "master"),
        predicate: ({ queryKey }) => {
          const url = String(queryKey.at(-1))
          return url.startsWith("documents") || url.startsWith("jobs")
        },
      })
    } finally {
      setRunning(false)
    }
  }

  const stateLabels: Record<ItemState, [string, string, "neutral" | "info" | "success" | "warning" | "danger"]> = {
    ready: ["Ready", "Sẵn sàng", "neutral"],
    invalid: ["Invalid file", "Tệp không hợp lệ", "danger"],
    initializing: ["Requesting slot…", "Đang khởi tạo…", "info"],
    uploading: ["Uploading…", "Đang tải tệp…", "info"],
    finalizing: ["Finalizing…", "Đang xác nhận…", "info"],
    quarantined: ["Quarantined · scanning", "Đang cách ly & quét", "success"],
    duplicate: ["Duplicate file", "Tệp trùng lặp", "warning"],
    failed: ["Failed", "Thất bại", "danger"],
  }

  const actionableCount = items.filter((i) => i.state === "ready" || i.state === "failed").length

  return (
    <Modal
      open
      wide
      onClose={() => !running && onClose()}
      title={t("Upload documents", "Tải chứng từ lên")}
      description={t(
        "Files enter quarantine for MIME, archive-limit and security scanning before processing.",
        "Tệp được đưa vào vùng cách ly để kiểm tra MIME, giới hạn nén và bảo mật trước khi xử lý.",
      )}
    >
      <form
        className="stack"
        onSubmit={(event) => {
          event.preventDefault()
          void runBatch()
        }}
      >
        <div className="fields">
          <label className="field">
            {t("Document type", "Loại chứng từ")}
            <select
              name="declaredType"
              value={declaredType}
              disabled={running}
              onChange={(event) => setDeclaredType(event.target.value as DeclaredType)}
            >
              {DECLARED_TYPES.map((value) => (
                <option key={value} value={value}>
                  {declaredTypeLabel(value, t)}
                </option>
              ))}
            </select>
          </label>
          {hasSuppliers && (
            <label className="field">
              {t("Supplier (optional)", "Nhà cung cấp (tùy chọn)")}
              <select
                name="supplierId"
                value={supplierId}
                disabled={running}
                onChange={(event) => setSupplierId(event.target.value)}
              >
                <option value="">{t("Detect from document", "Tự nhận diện từ chứng từ")}</option>
                {suppliers.data
                  ?.filter((s) => s.status === "ACTIVE")
                  .map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
              </select>
            </label>
          )}
        </div>

        <label className="doc-dropzone">
          <CloudUpload size={26} aria-hidden="true" />
          <strong>{t("Drop files here or choose from device", "Thả tệp tại đây hoặc chọn từ thiết bị")}</strong>
          <span className="small muted">
            {t(
              "PDF, non-macro XLSX, CSV, PNG, JPEG · Max 25 MiB per file · Up to 20 files",
              "PDF, XLSX không macro, CSV, PNG, JPEG · Tối đa 25 MiB/tệp · Tối đa 20 tệp",
            )}
          </span>
          <input
            aria-label={t("Choose document files", "Chọn tệp chứng từ")}
            type="file"
            multiple
            disabled={running}
            accept=".pdf,.xlsx,.csv,.png,.jpg,.jpeg"
            onChange={(event) => {
              addFiles(event.target.files)
              event.target.value = ""
            }}
          />
        </label>

        {batchWarning && (
          <p role="alert" className="notice danger">
            {batchWarning}
          </p>
        )}

        {items.length > 0 && (
          <div className="doc-queue" aria-live="polite">
            {items.map((item) => {
              const [en, vi, tone] = stateLabels[item.state]
              return (
                <div className="doc-queue-item" key={item.id}>
                  <div className="between">
                    <div>
                      {item.documentId && !running ? (
                        <Link href={"/documents/" + item.documentId} onClick={onClose} className="link">
                          {item.file.name}
                        </Link>
                      ) : (
                        <strong>{item.file.name}</strong>
                      )}
                      <div className="small muted">
                        {formatBytes(item.file.size)} · {item.contentType ?? t("Unsupported type", "Loại tệp không hỗ trợ")}
                      </div>
                    </div>
                    <div className="row">
                      <Badge tone={tone}>{t(en, vi)}</Badge>
                      <Button
                        size="icon"
                        variant="ghost"
                        disabled={running}
                        aria-label={t("Remove ", "Xóa ") + item.file.name}
                        onClick={() => setItems((prev) => prev.filter((x) => x.id !== item.id))}
                      >
                        <X />
                      </Button>
                    </div>
                  </div>
                  {item.errorCode && (
                    <div className="small muted">
                      {reason(item.errorCode, t) ?? item.errorCode} ({item.errorCode})
                    </div>
                  )}
                  {item.state === "duplicate" && (
                    <div className="between small">
                      <span>
                        {t("Matching SHA-256 already exists.", "Tệp có mã SHA-256 trùng đã tồn tại.")}{" "}
                        {item.duplicateOfId && (
                          <Link href={"/documents/" + item.duplicateOfId} onClick={onClose} className="link">
                            {t("View existing document", "Xem chứng từ hiện có")}
                          </Link>
                        )}
                      </span>
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={running}
                        onClick={() => void confirmDuplicate(item)}
                      >
                        <RefreshCw />
                        {t("Upload as distinct", "Tải lên như chứng từ mới")}
                      </Button>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}

        <div className="actions">
          <Button variant="outline" disabled={running} onClick={onClose}>
            {t("Close", "Đóng")}
          </Button>
          <Button type="submit" disabled={running || actionableCount === 0}>
            {running
              ? t("Uploading…", "Đang tải lên…")
              : items.some((i) => i.state === "failed")
                ? t("Retry failed files", "Thử lại tệp lỗi")
                : t("Upload & scan", "Tải lên & quét")}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
