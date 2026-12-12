import type { Member, Workspace, Handler, Action, Result } from "@/lib/model"
import { check, DomainError, find, hasRole, nextId } from "@/lib/permissions"
import { allowed } from "@/lib/navigation"
import { projectReviewDocuments } from "@/features/records/format"
import * as records from "@/features/records/server"
import * as purchasing from "@/features/purchasing/server"
import * as insights from "@/features/insights/server"
import * as settings from "./settings"
import { decide, snapshot } from "./decisions"
const handlers: Record<string, Handler> = {
  records: records.handle,
  purchasing: purchasing.handle,
  insights: insights.handle,
  settings: settings.handle,
}
export const errors: Record<string, [string, string]> = {
  ...purchasing.errors,
  ...insights.errors,
  ...records.errors,
  NOT_FOUND: ["This item could not be found.", "Không tìm thấy mục này."],
  FORBIDDEN: ["Your role cannot perform this action.", "Bạn không có quyền thực hiện thao tác này."],
  STALE: [
    "The workspace changed. Reload and review the new revision.",
    "Dữ liệu đã thay đổi. Tải lại và kiểm tra phiên bản mới.",
  ],
  SELF_APPROVAL: ["An independent approver is required.", "Cần người phê duyệt độc lập."],
  SELF_MEMBER: [
    "Another administrator must edit your membership.",
    "Quản trị viên khác phải sửa quyền của bạn.",
  ],
  CODE_USED: ["That name or code is already in use.", "Tên hoặc mã này đã được sử dụng."],
  WAREHOUSE_BUSY: [
    "Keep one active warehouse. Resolve open work and stock before archiving.",
    "Giữ ít nhất một kho hoạt động và xử lý hết đơn đang mở cùng tồn kho trước khi lưu trữ.",
  ],
  TOO_FEW: ["Add more independent approvers first.", "Cần thêm người phê duyệt độc lập."],
  REASON_REQUIRED: ["Enter a reason for rejection.", "Nhập lý do từ chối."],
  ORDER_CHANGED: [
    "The offer or product changed. Request a revised order.",
    "Báo giá hoặc sản phẩm đã đổi. Yêu cầu sửa đơn.",
  ],
  INVITE_INVALID: ["This code is invalid or expired for this workspace.", "Mã không hợp lệ hoặc đã hết hạn."],
  INVALID: ["Check your entries and try again.", "Kiểm tra dữ liệu và thử lại."],
  RATE_LIMIT: ["Too many requests. Wait a moment and try again.", "Quá nhiều yêu cầu. Vui lòng đợi rồi thử lại."],
  TOO_LARGE: ["Upload a smaller file.", "Vui lòng tải tệp nhỏ hơn."],
  UNAVAILABLE: [
    "Workspace unavailable. Check the local demo or service configuration.",
    "Không thể mở không gian làm việc. Kiểm tra cấu hình dịch vụ.",
  ],
  SESSION: ["The signed-in account changed. Reload this page.", "Tài khoản đã đổi. Tải lại trang."],
  CONFLICT: ["The retry key was used for different data.", "Khóa thử lại đã được sử dụng cho dữ liệu khác."],
}
export function perform(w: Workspace, actor: Member, input: Action) {
  const { action, payload } = input
  const domain = action.split(".")[0]
  check(actor.active, "FORBIDDEN", 403)
  if (action !== "approval.decide" && !Object.hasOwn(handlers, domain)) throw new DomainError("NOT_FOUND", 404)
  const result: Result =
    action === "approval.decide" ? decide(w, actor, payload) : handlers[domain](w, actor, action, payload)
  if (result.preview) return result
  if (action === "purchasing.order.submit") snapshot(w, find(w.orders, result.id!))
  const p = payload as { reason?: string; decision?: string } | undefined
  const reason = typeof p?.reason === "string" ? p.reason.slice(0, 500) : ""
  w.audit.unshift({
    id: nextId("EVT", w.audit),
    time: new Date().toISOString(),
    actor: actor.id,
    action: action === "approval.decide" ? "approval." + p?.decision : action,
    target: result.id ?? w.id,
    reason,
  })
  w.version++
  return result
}
export function project(w: Workspace, actor: Member): Workspace {
  const view = {
    ...w,
    threads: allowed(actor, "/copilot") ? w.threads.filter((t) => t.owner === actor.id) : [],
  }
  const see = (area: string) => allowed(actor, "/" + area)
  if (!see("catalog")) Object.assign(view, { offers: [], products: [], suppliers: [] })
  if (!see("catalog/imports")) view.imports = []
  if (!see("purchase-requests")) view.requests = []
  if (!see("invoices")) view.invoices = []
  if (!see("inventory")) Object.assign(view, { movements: [], stock: [], receipts: [] })
  if (!see("reports")) {
    if (!see("purchase-orders")) view.orders = []
    if (!see("inventory")) view.lots = []
    view.audit = []
    view.evaluations = []
  }
  if (!see("documents")) {
    const metadata =
      see("reports") || see("operations/jobs")
        ? w.documents.map((d) => ({
            ...d,
            name: see("reports") ? d.name : d.id,
            supplier: see("reports") ? d.supplier : "",
            hash: "",
            rows: see("reports")
              ? d.rows.map((r) => ({
                  id: r.id,
                  status: r.status,
                  raw: "",
                  quantity: null,
                  price: null,
                  reason: "",
                  source: "",
                  original: "",
                  version: r.version,
                  notes: [],
                }))
              : [],
          }))
        : []
    view.documents = see("review") ? projectReviewDocuments(w.documents, metadata) : metadata
  }
  if (!hasRole(actor, "Admin"))
    view.members = w.members.map((m) => (m.id === actor.id ? m : { ...m, roles: [] }))
  delete view.invitations
  return view
}
