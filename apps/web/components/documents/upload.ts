import type { Translate } from "@/lib/app"

export const MAX_FILE_BYTES = 25 * 1024 * 1024
export const MAX_BATCH_FILES = 20

const EXT_TO_MIME: Record<string, string> = {
  ".pdf": "application/pdf",
  ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  ".csv": "text/csv",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
}

const ALLOWED_MIMES = new Set(Object.values(EXT_TO_MIME))

export const DECLARED_TYPES = [
  "SUPPLIER_QUOTE",
  "PURCHASE_LIST",
  "SUPPLIER_INVOICE",
  "UNKNOWN",
] as const

export type DeclaredType = (typeof DECLARED_TYPES)[number]

export function declaredTypeLabel(value: string, t: Translate) {
  switch (value) {
    case "SUPPLIER_QUOTE":
      return t("Supplier quote", "Báo giá NCC")
    case "PURCHASE_LIST":
      return t("Purchase list", "Danh sách đặt mua")
    case "SUPPLIER_INVOICE":
      return t("Supplier invoice", "Hóa đơn NCC")
    case "UNKNOWN":
      return t("Unknown / Auto-detect", "Chưa rõ / Tự nhận diện")
    default:
      return value.replaceAll("_", " ")
  }
}

export function resolveContentType(file: { name: string; type?: string }): string | null {
  const lower = file.name.trim().toLowerCase()
  const dot = lower.lastIndexOf(".")
  const ext = dot >= 0 ? lower.slice(dot) : ""
  if (ext && Object.hasOwn(EXT_TO_MIME, ext)) return EXT_TO_MIME[ext]!
  const mime = file.type?.split(";")[0]?.trim().toLowerCase() ?? ""
  if (ext === "" && ALLOWED_MIMES.has(mime)) return mime
  return null
}

export async function sha256Hex(file: Blob): Promise<string | null> {
  if (typeof crypto === "undefined" || !crypto.subtle) return null
  try {
    const buffer = await file.arrayBuffer()
    const digest = await crypto.subtle.digest("SHA-256", buffer)
    return Array.from(new Uint8Array(digest))
      .map((byte) => byte.toString(16).padStart(2, "0"))
      .join("")
  } catch {
    return null
  }
}

export function formatBytes(bytes: number) {
  if (bytes < 1024) return bytes + " B"
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KiB"
  return (bytes / (1024 * 1024)).toFixed(2) + " MiB"
}

export function isDocumentActive(status: string) {
  return ["UPLOADING", "QUARANTINED", "QUEUED", "PROCESSING"].includes(status)
}
