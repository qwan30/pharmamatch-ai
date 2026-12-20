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
  FILE_INVALID: ["File format or contents are invalid.", "Định dạng hoặc nội dung tệp không hợp lệ."],
  MALWARE_DETECTED: [
    "Quarantine blocked a suspicious signature.",
    "Hệ thống cách ly đã chặn tệp có dấu hiệu độc hại.",
  ],
  LIMIT_EXCEEDED: [
    "File exceeds size, page or expansion limits.",
    "Tệp vượt quá giới hạn dung lượng, số trang hoặc giải nén.",
  ],
  MIME_MISMATCH: [
    "File content does not match its declared type.",
    "Nội dung tệp không khớp với loại tệp khai báo.",
  ],
  ZIP_BOMB: ["Archive expansion exceeded safety limits.", "Tệp nén vượt quá giới hạn an toàn khi giải nén."],
  MACRO_DETECTED: ["Spreadsheets with macros are not allowed.", "Không chấp nhận bảng tính có macro."],
  EXTERNAL_LINKS: [
    "External workbook links are not allowed.",
    "Không chấp nhận liên kết ngoài trong bảng tính.",
  ],
  XML_BOMB: ["Unsafe XML entities were rejected.", "Từ chối tệp chứa thực thể XML không an toàn."],
  PDF_ENCRYPTED: ["Password-protected PDFs are not supported.", "Không hỗ trợ tệp PDF có mật khẩu."],
  PDF_ACTIVE_CONTENT: [
    "PDF contains active scripts or embedded actions.",
    "Tệp PDF chứa mã lệnh hoặc hành động nhúng không an toàn.",
  ],
  PDF_MALFORMED: ["PDF structure could not be verified.", "Không thể xác minh cấu trúc tệp PDF."],
  PAGE_LIMIT_EXCEEDED: ["PDF exceeds the 50-page limit.", "Tệp PDF vượt quá giới hạn 50 trang."],
  IMAGE_PIXEL_BOMB: ["Image dimensions exceed the safety cap.", "Kích thước ảnh vượt quá giới hạn an toàn."],
  DUPLICATE_DOCUMENT: ["An identical file was already uploaded.", "Tệp giống hệt đã được tải lên trước đó."],
  SHA256_MISMATCH: ["Uploaded content checksum did not match.", "Mã kiểm tra SHA-256 của tệp không khớp."],
  STALE_FENCE: [
    "Worker lease expired before commit.",
    "Phiên giữ tác vụ của worker đã hết hạn trước khi ghi nhận.",
  ],
  STALE_RUN: ["A newer processing run superseded this job.", "Một lần chạy mới hơn đã thay thế tác vụ này."],
  UPLOAD_EXPIRED: [
    "Upload link expired. Start a new upload.",
    "Liên kết tải lên đã hết hạn. Hãy tải lên lại.",
  ],
  CAPABILITY_INVALID: [
    "Upload or preview link is invalid or expired.",
    "Liên kết tải lên hoặc xem trước không hợp lệ hoặc đã hết hạn.",
  ],
  NOT_RETRYABLE: ["This state cannot be retried.", "Trạng thái hiện tại không thể thử lại."],
  NOT_CANCELLABLE: ["This state cannot be cancelled.", "Trạng thái hiện tại không thể hủy."],
  INVALID_STATE: [
    "Action is not valid in the current state.",
    "Thao tác không hợp lệ ở trạng thái hiện tại.",
  ],
  FORMULA_MISSING_CACHED_VALUE: [
    "Spreadsheet formula had no cached value; left blank for review.",
    "Ô công thức không có giá trị lưu sẵn; để trống để kiểm duyệt.",
  ],
  FORMULA_NOT_EXECUTED: [
    "Spreadsheet formulas are never executed; cached values only.",
    "Không thực thi công thức bảng tính; chỉ đọc giá trị lưu sẵn.",
  ],
  LINE_TOTAL_MISMATCH: [
    "Check the quantity and unit price against the source total.",
    "Kiểm tra số lượng và đơn giá theo thành tiền trên chứng từ.",
  ],
  AMBIGUOUS_COLUMNS: [
    "Multiple columns describe the same field. Request a corrected file.",
    "Nhiều cột cùng mô tả một trường. Hãy yêu cầu tệp đã chỉnh sửa.",
  ],
  COLUMN_COUNT_MISMATCH: [
    "The row does not align with the header. Check delimiters and upload a corrected file.",
    "Dòng không khớp tiêu đề. Kiểm tra dấu phân cách và tải lại tệp đã sửa.",
  ],
  UNSUPPORTED_TOTAL: [
    "The summary total needs a separate check. Request an itemized source.",
    "Cần kiểm tra riêng tổng tiền. Hãy yêu cầu chứng từ chi tiết từng dòng.",
  ],
  UNKNOWN_PRICE_BASIS: [
    "The source does not establish the net price. Verify tax and discounts before re-uploading.",
    "Chưa rõ đơn giá trước thuế. Xác minh thuế và chiết khấu trước khi tải lại.",
  ],
  AMBIGUOUS_LOCALE: [
    "Verify the separators against the source and enter the exact amount in VND.",
    "Đối chiếu dấu phân cách trên chứng từ và nhập đúng số tiền bằng VND.",
  ],
  ZERO_PRICE_UNVERIFIED: [
    "A zero price needs an approved free sample policy. Verify the source price or exclude this row.",
    "Giá bằng 0 cần chính sách hàng mẫu đã phê duyệt. Hãy kiểm tra giá gốc hoặc loại dòng này.",
  ],
  UNSUPPORTED_CURRENCY: ["Request a quote in VND.", "Yêu cầu báo giá bằng VND."],
  INVALID_PRICE: ["Verify the integer VND amount.", "Kiểm tra số tiền nguyên bằng VND."],
  INVALID_QUANTITY: ["Verify the number of whole packs.", "Kiểm tra số lượng nguyên theo quy cách đóng gói."],
  MISSING_REQUIRED_FIELD: [
    "A required value is missing. Check the source.",
    "Thiếu giá trị bắt buộc. Hãy kiểm tra chứng từ.",
  ],
  INSUFFICIENT_EVIDENCE: [
    "There is too little evidence to identify this product. Check the original row.",
    "Chưa đủ bằng chứng để định danh sản phẩm. Hãy kiểm tra dòng gốc.",
  ],
  NO_CANDIDATES: [
    "No catalog candidate was found. Check the identifiers before proposing a new SKU.",
    "Không tìm thấy ứng viên trong danh mục. Kiểm tra mã định danh trước khi đề xuất SKU mới.",
  ],
  AMBIGUOUS_DECIMAL_SEPARATOR: [
    "Price separator is ambiguous and requires human confirmation.",
    "Dấu phân cách thập phân không rõ ràng, cần người kiểm duyệt xác nhận.",
  ],
  EVIDENCE_MISSING: [
    "Extracted field lacked a verifiable source anchor.",
    "Trường trích xuất thiếu neo bằng chứng nguồn hợp lệ.",
  ],
  PROMPT_INJECTION_DETECTED: [
    "Untrusted instruction-like text was isolated as plain data.",
    "Văn bản giống lệnh điều khiển đã được cô lập như dữ liệu thuần.",
  ],
  AI_BUDGET_EXCEEDED: [
    "Daily AI token budget reached; routed for human review.",
    "Đã chạm hạn mức token AI trong ngày; chuyển kiểm duyệt thủ công.",
  ],
  MODEL_SCHEMA_INVALID: [
    "AI output failed strict schema validation; routed for review.",
    "Kết quả AI không đạt kiểm tra lược đồ; chuyển kiểm duyệt.",
  ],
  PROVIDER_429: [
    "AI provider rate-limited; bounded fallback exhausted.",
    "Nhà cung cấp AI giới hạn tốc độ; đã hết lượt dự phòng.",
  ],
  PROVIDER_5XX: [
    "AI provider temporarily unavailable; routed for review.",
    "Nhà cung cấp AI tạm thời gián đoạn; chuyển kiểm duyệt.",
  ],
  OCR_LOW_QUALITY: [
    "Low OCR quality detected; verify fields against the source page.",
    "Chất lượng OCR thấp; vui lòng đối chiếu với trang gốc.",
  ],
  EXTRACTION_INCOMPLETE: [
    "Extraction incomplete; inspect flagged fields before proceeding.",
    "Trích xuất chưa đầy đủ; kiểm tra các trường được gắn cờ trước khi tiếp tục.",
  ],
  MATCH_POLICY_MISMATCH: [
    "Core gate verification disagreed with proposed match policy.",
    "Kiểm định cổng quy tắc tại Core không khớp với chính sách đề xuất.",
  ],
  STRENGTH_MISMATCH: ["Active ingredient strength does not match.", "Hàm lượng hoạt chất không khớp."],
  FORM_MISMATCH: ["Dosage form does not match.", "Dạng bào chế không khớp."],
  RELEASE_MISMATCH: ["Release type does not match.", "Kiểu giải phóng không khớp."],
  COMPONENT_MISMATCH: ["Active ingredient components differ.", "Thành phần hoạt chất không khớp."],
  MANUFACTURER_MISMATCH: ["Manufacturer does not match.", "Nhà sản xuất không khớp."],
  VERIFIED_IDENTIFIER: [
    "Matched via unique verified identifier with all identity gates passing.",
    "Khớp qua mã định danh đã xác minh và vượt qua toàn bộ cổng quy tắc.",
  ],
  CALIBRATED_AUTO_DISABLED: [
    "Calibrated auto-match is disabled; human review required.",
    "Tự động khớp hiệu chuẩn đang tắt; cần kiểm duyệt thủ công.",
  ],
  INDEX_STALE: [
    "Catalog index is behind latest SKU revisions.",
    "Chỉ mục danh mục chưa cập nhật phiên bản SKU mới nhất.",
  ],
  INDEX_UNAVAILABLE: [
    "Vector index unavailable; exact verified SQL path only.",
    "Chỉ mục vector tạm gián đoạn; chỉ dùng đối khớp SQL xác minh.",
  ],
  CLAIM_CONFLICT: [
    "This review task is actively claimed by another reviewer or changed version.",
    "Tác vụ duyệt này đang được người khác giữ hoặc đã thay đổi phiên bản.",
  ],
  HARD_GATE_CONFLICT: [
    "Cannot confirm match: one or more G01–G11 identity gates failed or remain unknown. Correct evidence and rematch instead.",
    "Không thể xác nhận khớp: một hoặc nhiều cổng định danh G01–G11 không đạt hoặc chưa rõ. Hãy sửa bằng chứng và đối khớp lại.",
  ],
  UNRESOLVED_REVIEW_TASKS: [
    "Resolve all open review tasks before applying this document.",
    "Hoàn tất tất cả tác vụ kiểm duyệt trước khi áp dụng chứng từ.",
  ],
  ALL_ROWS_EXCLUDED: [
    "Every row is excluded. Reopen or confirm at least one row before applying.",
    "Tất cả các dòng đã bị loại. Hãy xác nhận ít nhất một dòng trước khi áp dụng.",
  ],
  NOT_CLAIMED_BY_ACTOR: [
    "Claim this task before saving corrections or decisions.",
    "Hãy nhận duyệt tác vụ này trước khi lưu chỉnh sửa hoặc quyết định.",
  ],
  ALREADY_APPLIED: ["This document has already been applied.", "Chứng từ này đã được áp dụng."],
  UNSUPPORTED_APPLY_TYPE: [
    "Document apply for this type is not enabled yet.",
    "Chưa hỗ trợ áp dụng cho loại chứng từ này.",
  ],
  RECOMMENDATION_STALE: [
    "The offers or stock changed. Preview sourcing again before creating drafts.",
    "Báo giá hoặc tồn kho đã thay đổi. Xem lại phương án trước khi tạo đơn nháp.",
  ],
  WAREHOUSE_UNSUPPORTED: ["Warehouse outside delivery area.", "Kho nằm ngoài khu vực giao hàng."],
  QUOTE_UNVERIFIED: ["No verified quote row.", "Thiếu dòng báo giá đã xác minh."],
  TAX_UNKNOWN: ["Tax rate missing.", "Thiếu thuế suất."],
  SHIPPING_UNKNOWN: ["Freight missing.", "Thiếu phí vận chuyển."],
  AVAILABILITY_UNKNOWN: ["Supplier quantity unknown.", "Chưa rõ số lượng nhà cung cấp có thể giao."],
  OFFER_ALREADY_USED: ["Offer allocated to another line.", "Báo giá đã phân bổ cho dòng khác."],
  LATE_DELIVERY: ["Delivery would miss the required date.", "Giao hàng sau ngày cần."],
  CHECK_DUPLICATE: ["Check for overlapping requests or orders.", "Kiểm tra yêu cầu hoặc đơn hàng trùng."],
  CHECK_EXCESS: ["Open orders may already cover demand.", "Đơn đang mở có thể đã đủ nhu cầu."],
  BUDGET_LIMIT: ["Remaining budget is insufficient.", "Hạn mức còn lại không đủ."],
  STOCK_COVERS_DEMAND: [
    "Available stock already covers demand. Check the request before ordering.",
    "Tồn khả dụng đã đủ nhu cầu. Kiểm tra lại yêu cầu trước khi mua.",
  ],
  ALLOCATION_LIMIT: ["Allocation limit reached.", "Đã đạt giới hạn phân bổ."],
  UNALLOCATED_DEMAND: ["Some demand remains open.", "Một phần nhu cầu chưa được phân bổ."],
  PARTIAL_ALLOCATION: ["Demand cannot be filled by this plan.", "Phương án này chưa đáp ứng đủ nhu cầu."],
  OFFER_INACTIVE: ["Inactive offer.", "Báo giá ngừng hiệu lực."],
  SUPPLIER_INACTIVE: ["Inactive supplier.", "Nhà cung cấp đã ngừng hoạt động."],
  SKU_INACTIVE_OR_STALE: ["SKU inactive or revised.", "SKU ngừng hoạt động hoặc đã thay đổi."],
  OFFER_NOT_YET_VALID: ["Offer not yet valid.", "Báo giá chưa có hiệu lực."],
  MOQ_EXCEEDS_DEMAND: ["Minimum exceeds demand.", "Số lượng tối thiểu vượt nhu cầu."],
  OUT_OF_STOCK: ["Supplier out of stock.", "Nhà cung cấp hết hàng."],
  ALLOCATION_EXCEEDED: [
    "Allocated quantity exceeds remaining requested packs.",
    "Số lượng phân bổ vượt quá số hộp còn lại của yêu cầu mua.",
  ],
  OVER_ALLOCATED: [
    "Allocated quantity exceeds remaining requested packs.",
    "Số lượng phân bổ vượt quá số hộp còn lại của yêu cầu mua.",
  ],
  SELF_APPROVAL_DENIED: [
    "Separation of duties: creator, submitter, or last editor cannot approve this purchase order.",
    "Tách biệt nhiệm vụ: người tạo, người trình hoặc người sửa cuối không được tự phê duyệt đơn này.",
  ],
  SOD_VIOLATION: [
    "Separation of duties requires an independent authorized approver.",
    "Quy tắc tách biệt nhiệm vụ yêu cầu người phê duyệt độc lập có thẩm quyền.",
  ],
  DUPLICATE_APPROVER: [
    "A different authorized approver is required for the second approval step.",
    "Cần một người phê duyệt độc lập khác cho bước duyệt thứ hai.",
  ],
  OFFER_EXPIRED: [
    "Backing supplier offer has expired; revise and re-approve before dispatch.",
    "Báo giá nhà cung cấp đã hết hạn; cần chỉnh sửa và phê duyệt lại trước khi gửi.",
  ],
  APPROVAL_INVALIDATED: [
    "Approval was invalidated due to revision change or expired offer. Re-submit for approval.",
    "Phê duyệt đã bị hủy hiệu lực do thay đổi phiên bản hoặc báo giá hết hạn. Hãy trình duyệt lại.",
  ],
  SNAPSHOT_MISMATCH: [
    "Purchase order snapshot changed since it was loaded. Reload before approving.",
    "Bản chụp đơn mua hàng đã thay đổi. Tải lại trước khi phê duyệt.",
  ],
  OVER_RECEIPT: [
    "Received quantity exceeds remaining open packs on this purchase order line.",
    "Số lượng nhập vượt quá số hộp còn lại của dòng đơn mua hàng này.",
  ],
  NEGATIVE_STOCK: [
    "Stock movement would result in a negative lot balance.",
    "Biến động tồn kho không được làm âm số dư lô hàng.",
  ],
  NEGATIVE_STOCK_BLOCKED: [
    "Stock movement would result in a negative lot balance.",
    "Biến động tồn kho không được làm âm số dư lô hàng.",
  ],
  ISSUE_NOT_WAIVABLE: [
    "This reconciliation blocker is non-waivable and must be corrected before acceptance.",
    "Lỗi đối soát này không thể miễn trừ và phải được xử lý trước khi chấp nhận hóa đơn.",
  ],
  INVOICE_DUPLICATE: [
    "An invoice with this normalized number already exists for this supplier.",
    "Số hóa đơn này đã tồn tại cho nhà cung cấp hiện tại.",
  ],
  QTY_OVER_RECEIPT: [
    "Billed quantity exceeds accepted goods receipt quantity.",
    "Số lượng trên hóa đơn vượt quá số lượng đã nhập kho.",
  ],
  QTY_OVER_PO: [
    "Billed quantity exceeds approved purchase order quantity.",
    "Số lượng trên hóa đơn vượt quá số lượng trên đơn mua hàng đã duyệt.",
  ],
  ALREADY_BILLED: [
    "Billed packs exceed unbilled accepted receipts across invoices.",
    "Số hộp xuất hóa đơn vượt quá số lượng đã nhập kho chưa lập hóa đơn.",
  ],
  UNIT_PRICE_VARIANCE: [
    "Billed unit price exceeds the approved PO snapshot tolerance.",
    "Đơn giá trên hóa đơn vượt ngưỡng chênh lệch so với bản chụp PO đã duyệt.",
  ],
  TAX_VARIANCE: [
    "Billed tax differs from the expected tax calculation.",
    "Tiền thuế trên hóa đơn chênh lệch so với mức tính dự kiến.",
  ],
  TOTAL_VARIANCE: [
    "Invoice total differs from the sum of reconciled lines.",
    "Tổng hóa đơn chênh lệch so với tổng các dòng đã đối soát.",
  ],
  NO_PO_LINK: ["Invoice has no linked purchase order.", "Hóa đơn chưa được liên kết với đơn mua hàng."],
  NO_ELIGIBLE_RECEIPT: [
    "No eligible posted goods receipt exists for this purchase order line.",
    "Chưa có phiếu nhập kho hợp lệ đã ghi sổ cho dòng đơn mua hàng này.",
  ],
  PO_CLOSURE_BLOCKED: [
    "Purchase order cannot be closed while receipts, invoices, or returns remain open.",
    "Không thể đóng đơn mua hàng khi còn phiếu nhập, hóa đơn hoặc trả hàng chưa hoàn tất.",
  ],
  LOT_EXPIRED: [
    "Expired lots cannot be moved back to available stock.",
    "Lô hàng đã hết hạn không thể chuyển lại trạng thái khả dụng.",
  ],
  DISPOSITION_LOCKED: [
    "Lot disposition cannot be changed in its current state.",
    "Không thể thay đổi trạng thái kiểm định của lô hàng ở trạng thái hiện tại.",
  ],
  NON_WAIVABLE_ISSUE: [
    "This reconciliation blocker is non-waivable and must be corrected before acceptance.",
    "Lỗi đối soát này không thể miễn trừ và phải được xử lý trước khi chấp nhận hóa đơn.",
  ],
  DUPLICATE_INVOICE: [
    "An invoice with this normalized number already exists for this supplier.",
    "Số hóa đơn này đã tồn tại cho nhà cung cấp hiện tại.",
  ],
  DOUBLE_BILLED_QTY: [
    "Billed packs exceed unbilled accepted receipts across invoices.",
    "Số hộp xuất hóa đơn vượt quá số lượng đã nhập kho chưa lập hóa đơn.",
  ],
  QTY_EXCEEDS_RECEIVED: [
    "Billed quantity exceeds accepted goods receipt quantity.",
    "Số lượng trên hóa đơn vượt quá số lượng đã nhập kho.",
  ],
  PRICE_VARIANCE: [
    "Billed unit price exceeds the approved PO snapshot tolerance.",
    "Đơn giá trên hóa đơn vượt ngưỡng chênh lệch so với bản chụp PO đã duyệt.",
  ],
  NO_RECEIPT: [
    "No posted goods receipt exists for this purchase order line.",
    "Chưa có phiếu nhập kho đã ghi sổ cho dòng đơn mua hàng này.",
  ],
  UNLINKED_LINE: [
    "Invoice line could not be linked to an approved purchase order line.",
    "Dòng hóa đơn chưa liên kết được với dòng đơn mua hàng hợp lệ.",
  ],
  PO_CLOSE_BLOCKED: [
    "Purchase order cannot be closed while receipts, invoices, or returns remain open.",
    "Không thể đóng đơn mua hàng khi còn phiếu nhập, hóa đơn hoặc trả hàng chưa hoàn tất.",
  ],
}
export function reason(code: string, t: Translate) {
  const label = reasons[code]
  return label ? t(...label) : undefined
}
