import type { Handler } from "../../lib/model"
import { manage } from "./catalogue"
import { documents } from "./documents"
export { seedDocuments } from "./seed"

export const handle: Handler = (w, actor, action, payload) => {
  const handler = ["records.upload", "records.review", "records.apply", "records.cancel", "records.retry"].includes(
    action,
  )
    ? documents
    : manage
  return handler(w, actor, action, payload)
}
export const errors: Record<string, [string, string]> = {
  INVALID_FILE: [
    "Invalid spreadsheet or encoding. Use the template and try again.",
    "Tệp hoặc mã hóa không hợp lệ. Hãy dùng tệp mẫu.",
  ],
  BAD_HEADERS: ["Column names do not match the template.", "Tên cột không khớp tệp mẫu."],
  ROW_LIMIT: ["Use a file with 1–5,000 rows.", "Dùng tệp từ 1 đến 5.000 dòng."],
  UNSUPPORTED_FILE: ["This file type is not supported.", "Chưa hỗ trợ loại tệp này."],
  DUPLICATE_DOCUMENT: ["This document already exists.", "Chứng từ đã tồn tại."],
  DUPLICATE_LINE: ["Review duplicate SKUs before applying.", "Kiểm tra các SKU trùng trước khi áp dụng."],
  INVALID_PRODUCT: ["Check the required identity and pack fields.", "Kiểm tra thông tin định danh và quy cách."],
  DUPLICATE_CODE: ["The SKU or identifier already exists.", "SKU hoặc mã định danh đã tồn tại."],
  DUPLICATE_SUPPLIER: ["This supplier name already exists.", "Tên nhà cung cấp đã tồn tại."],
  SELF_APPROVAL: ["Another catalog manager must approve this code.", "Cần quản lý danh mục khác duyệt mã này."],
  INACTIVE: ["This record is no longer active.", "Bản ghi đã ngừng hoạt động."],
  STALE_PRODUCT: [
    "The product revision changed. Verify the identity again.",
    "Phiên bản sản phẩm đã đổi. Hãy xác minh lại.",
  ],
  EXPIRED_OFFER: ["Choose a current or future valid-through date.", "Chọn hạn hiệu lực từ hôm nay."],
  INVALID_MOQ: ["The minimum exceeds the available quantity.", "Số lượng tối thiểu vượt số lượng hiện có."],
  MULTI_INVOICE: [
    "This workspace supports one SKU per invoice draft.",
    "Không gian này hỗ trợ một SKU mỗi hóa đơn nháp.",
  ],
  LOCKED_DOCUMENT: [
    "This document cannot be changed in its current state.",
    "Không thể thay đổi chứng từ ở trạng thái này.",
  ],
  IDENTITY_GATE_FAILED: [
    "Identity checks failed. Inspect the source or exclude the row.",
    "Không khớp định danh. Kiểm tra nguồn hoặc loại dòng.",
  ],
  EVIDENCE_REQUIRED: [
    "Select matching source evidence and explain the correction.",
    "Chọn bằng chứng phù hợp và nêu lý do sửa.",
  ],
  MISSING_VALUES: ["Check the quantity and net price.", "Kiểm tra số lượng và đơn giá."],
  CLAIM_REQUIRED: [
    "Claim this task before editing. Another reviewer may hold the lease.",
    "Nhận tác vụ trước khi sửa. Người khác có thể đang xử lý.",
  ],
  REVIEW_REASON: ["Enter a reason to continue.", "Nhập lý do để tiếp tục."],
}
