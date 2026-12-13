import type { Translate } from "@/lib/app"

const reasons: Record<string, [string, string]> = {
  INVALID_PACK: ["Check the pack levels and unit counts.", "Kiểm tra các cấp đóng gói và số lượng."],
  PACK_MISMATCH: ["Pack sizes differ.", "Quy cách đóng gói không khớp."],
  INVALID_COMPONENT: [
    "Check ingredient, strength and base unit.",
    "Kiểm tra hoạt chất, hàm lượng và đơn vị cơ sở.",
  ],
  INVALID_COMPONENTS: ["Check the components column.", "Kiểm tra cột components."],
  INVALID_IDENTIFIER: ["Check the identifier type and value.", "Kiểm tra loại và giá trị mã định danh."],
  INVALID_IDENTIFIERS: ["Check the identifiers column.", "Kiểm tra cột identifiers."],
  IDENTIFIER_CONFLICT: [
    "This identifier is already verified on another SKU.",
    "Mã định danh đã được xác minh cho SKU khác.",
  ],
  DUPLICATE_IDENTIFIER: ["Duplicate identifier.", "Trùng mã định danh."],
  DUPLICATE_SKU: ["Duplicate SKU code.", "Trùng mã SKU."],
  SKU_CONFLICT: ["This SKU code is already in use.", "Mã SKU đã được sử dụng."],
  MISSING_IDENTITY: ["Required identity details are missing.", "Thiếu thông tin định danh bắt buộc."],
  IDENTITY_CONFLICT: ["Product identity differs.", "Định danh sản phẩm không khớp."],
  UNKNOWN_MANUFACTURER: ["Manufacturer not found.", "Không tìm thấy nhà sản xuất."],
  UNKNOWN_INGREDIENT: ["Ingredient not found.", "Không tìm thấy hoạt chất."],
  INVALID_SPREADSHEET: [
    "Check the file format and template headers.",
    "Kiểm tra định dạng tệp và tiêu đề của mẫu.",
  ],
  FORMULA: ["Formula cells are not allowed.", "Không chấp nhận ô chứa công thức."],
  INVALID_COLUMN_COUNT: ["Incorrect column count.", "Số cột không đúng."],
  DRAFT: ["Draft product.", "Sản phẩm nháp."],
  UNCHANGED: ["Already in the catalog.", "Đã có trong danh mục."],
  SELF_APPROVAL: ["Another reviewer must verify this record.", "Cần người khác xác minh bản ghi này."],
  STALE_VERSION: [
    "The record changed. Reload before saving again.",
    "Dữ liệu đã thay đổi. Tải lại trước khi lưu.",
  ],
  STALE_SKU: ["The SKU revision has changed.", "Phiên bản SKU đã thay đổi."],
  STALE_OFFER: ["The offer has changed.", "Báo giá đã thay đổi."],
  NOT_YET_VALID: ["Not yet valid.", "Chưa có hiệu lực."],
  EXPIRED: ["Expired.", "Đã hết hạn."],
  INACTIVE: ["Supplier or offer inactive.", "Nhà cung cấp hoặc báo giá đã ngừng hoạt động."],
  WAREHOUSE: ["Warehouse not covered.", "Không áp dụng cho kho này."],
  MOQ: ["Below the minimum quantity.", "Chưa đạt số lượng tối thiểu."],
  INSUFFICIENT_STOCK: ["Insufficient stock.", "Không đủ hàng."],
}
export function reason(code: string, t: Translate) {
  const label = reasons[code]
  return label ? t(...label) : undefined
}
