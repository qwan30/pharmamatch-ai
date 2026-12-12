import { useEffect, useRef, useState } from "react"
import { CloudUpload, Download, X } from "lucide-react"
import Link from "next/link"
import { Button, Modal, Badge } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { SourceDoc } from "@/lib/model"
import { csv, kinds, maxBytes, productFields } from "./format"
import { download, kindName, SupplierFilter } from "./shared"

type Entry = {
  file: File
  state: "ready" | "invalid" | "sending" | "failed" | "sent" | "duplicate"
  href?: string
}
function read(file: File) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader()
    reader.addEventListener("load", () => resolve(String(reader.result).split(",")[1]))
    reader.addEventListener("error", () => reject(reader.error))
    reader.readAsDataURL(file)
  })
}
export function Upload({ catalog = false, onClose }: { catalog?: boolean; onClose: () => void }) {
  const { w, act, t, go, notify, pending } = useApp()
  const [supplier, setSupplier] = useState("")
  const [kind, setKind] = useState<SourceDoc["kind"]>("SUPPLIER_QUOTE")
  const [items, setItems] = useState<Entry[]>([])
  const [queue, setQueue] = useState<number[]>([])
  const busy = queue.length > 0
  const running = useRef(false)
  const states = {
    ready: t("Ready to upload", "Có thể tải lên"),
    invalid: t("Invalid file or size", "Sai tệp hoặc kích thước"),
    sending: t("Uploading & validating…", "Đang tải và kiểm tra…"),
    failed: t("Failed", "Thất bại"),
    sent: t("Uploaded", "Đã tải lên"),
    duplicate: t("Already uploaded", "Đã tải trước đó"),
  }
  function add(files: FileList | null) {
    if (!files || busy) return
    if (items.length + files.length > (catalog ? 1 : 20)) {
      notify(
        catalog ? t("Choose one file.", "Chọn một tệp.") : t("Choose up to 20 files.", "Chọn tối đa 20 tệp."),
      )
      return
    }
    setItems([
      ...items,
      ...Array.from(files).map((file): Entry => ({
        file,
        state: /\.(csv|xlsx)$/i.test(file.name) && file.size && file.size <= maxBytes ? "ready" : "invalid",
      })),
    ])
  }
  const waiting = (item: Entry) => item.state === "ready" || item.state === "failed"
  useEffect(() => {
    if (!queue.length || pending || running.current) return
    if (
      items.some(
        (item) => item.state === "sent" && !w.documents.some((d) => "/documents/" + d.id === item.href),
      )
    )
      return
    const index = queue[0]
    const item = items[index]
    running.current = true
    function finish(state: Entry["state"], href?: string) {
      setItems((old) => old.map((v, i) => (index === i ? { ...v, state, href } : v)))
      setQueue((old) => old.slice(1))
      running.current = false
    }
    read(item.file)
      .then((data) =>
        act(catalog ? "records.preview" : "records.upload", {
          data,
          name: item.file.name,
          kind,
          supplier: kind === "PURCHASE_LIST" ? "" : supplier,
        }),
      )
      .then((result) => {
        if (catalog && result?.href) {
          onClose()
          go(result.href)
          return
        }
        finish(
          !result ? "failed" : result.message === "DUPLICATE_DOCUMENT" ? "duplicate" : "sent",
          result?.href,
        )
      })
      .catch(() => finish("failed"))
  }, [items, queue, pending, w.documents, act, catalog, go, kind, onClose, supplier])
  const template = catalog
    ? csv([[...productFields]])
    : csv([
        ["sku", "quantity", "price"],
        ...w.products
          .filter((p) => p.active)
          .slice(0, 1)
          .map((p) => [p.id, null, null]),
      ])
  return (
    <Modal
      open
      onClose={() => {
        if (!busy) onClose()
      }}
      title={catalog ? t("Import products", "Nhập sản phẩm") : t("Upload documents", "Tải chứng từ lên")}
    >
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault()
          setQueue(items.flatMap((item, i) => (waiting(item) ? [i] : [])))
        }}
      >
        {!catalog && (
          <div className="fields">
            <label className="field">
              {t("Document type", "Loại chứng từ")}
              <select
                value={kind}
                disabled={busy}
                onChange={(e) => setKind(e.target.value as SourceDoc["kind"])}
              >
                {kinds.map((k) => (
                  <option key={k} value={k}>
                    {kindName(t, k)}
                  </option>
                ))}
              </select>
            </label>
            {kind !== "PURCHASE_LIST" && (
              <label className="field">
                {t("Supplier", "Nhà cung cấp")}
                <SupplierFilter active required value={supplier} onChange={setSupplier} />
              </label>
            )}
          </div>
        )}
        <label className="rec-drop">
          <CloudUpload size={28} />
          <strong>{t("Drop files here or choose files", "Thả tệp tại đây hoặc chọn tệp")}</strong>
          <span className="muted small">
            {t(
              "UTF-8 CSV or single-sheet XLSX · 25 MiB per file · 5,000 rows",
              "CSV UTF-8 hoặc XLSX một trang tính · 25 MiB mỗi tệp · 5.000 dòng",
            )}
          </span>
          <input
            aria-label={t("Choose files", "Chọn tệp")}
            type="file"
            disabled={busy}
            multiple={!catalog}
            accept=".csv,.xlsx"
            onChange={(e) => {
              add(e.target.files)
              e.target.value = ""
            }}
          />
        </label>
        <div className="row">
          <Button
            variant="outline"
            size="sm"
            onClick={() => download(catalog ? "catalog.csv" : "documents.csv", template)}
          >
            <Download />
            {t("CSV template", "Mẫu CSV")}
          </Button>
          <span className="small muted">
            {t(
              "XLSX expanded limit 12 MiB. Use plain values only.",
              "Giới hạn XLSX giải nén 12 MiB. Chỉ dùng giá trị thuần.",
            )}
          </span>
        </div>
        {!catalog && (
          <p className="notice">
            {t(
              "Use SKU codes, whole packs and net VND per pack. PDF, photo OCR and virus scanning are offline. Upload trusted synthetic files only.",
              "Nhập mã SKU, số hộp nguyên và đơn giá trước thuế (VND). Chưa kết nối PDF, OCR ảnh và quét vi-rút. Chỉ dùng dữ liệu giả lập đáng tin cậy.",
            )}
          </p>
        )}
        <div className="rec-files" aria-live="polite">
          {items.map((entry, i) => (
            <div key={i} className="between">
              <span>
                {entry.href && !busy ? (
                  <Link href={entry.href} onClick={onClose} className="link">
                    {entry.file.name}
                  </Link>
                ) : (
                  entry.file.name
                )}
              </span>
              <div className="row">
                <Badge
                  tone={
                    entry.state === "failed" || entry.state === "invalid"
                      ? "danger"
                      : entry.state === "sent"
                        ? "success"
                        : "neutral"
                  }
                >
                  {states[queue[0] === i ? "sending" : entry.state]}
                </Badge>
                <Button
                  size="icon"
                  variant="ghost"
                  disabled={busy}
                  aria-label={t("Remove ", "Xóa ") + entry.file.name}
                  onClick={() => setItems(items.filter((_, j) => j !== i))}
                >
                  <X />
                </Button>
              </div>
            </div>
          ))}
        </div>
        <div className="actions">
          {busy ? (
            <Button
              variant="outline"
              onClick={() => {
                setQueue((q) => q.slice(0, 1))
              }}
            >
              {t("Stop after this file", "Dừng sau tệp này")}
            </Button>
          ) : (
            <Button variant="outline" onClick={onClose}>
              {t("Close", "Đóng")}
            </Button>
          )}
          <Button type="submit" disabled={!items.some(waiting) || pending || busy}>
            {catalog
              ? t("Preview import", "Xem trước")
              : items.some((i) => i.state === "failed")
                ? t("Retry failed files", "Thử lại tệp lỗi")
                : t("Upload", "Tải lên")}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
