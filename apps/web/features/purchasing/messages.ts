export const messages: Record<string, [string, string]> = {
  BAD_STATE: [
    "This record has changed. Check its current status.",
    "Trạng thái đã thay đổi. Vui lòng kiểm tra lại.",
  ],
  INACTIVE: ["Select an active warehouse and SKU.", "Chọn kho và SKU đang hoạt động."],
  OFFER_INVALID: [
    "Check the supplier, SKU revision, minimum quantity, available packs and validity.",
    "Kiểm tra nhà cung cấp, phiên bản SKU, số lượng tối thiểu, tồn kho và hiệu lực.",
  ],
  STALE_TERMS: [
    "Terms changed. Review current offers and save a new draft.",
    "Điều khoản đã thay đổi. Xem lại báo giá và lưu bản nháp mới.",
  ],
  AMOUNT_INVALID: [
    "Enter a valid quantity and whole VND amount within range.",
    "Nhập số lượng hợp lệ và số tiền VND nguyên trong giới hạn.",
  ],
  ALLOCATION: [
    "Check the remaining quantity for each SKU. Cancel a linked draft before reallocating.",
    "Kiểm tra số lượng còn lại của từng SKU. Hủy bản nháp đã liên kết trước khi phân bổ lại.",
  ],
  NEED_DATE: ["Choose today or a later date.", "Chọn ngày hôm nay hoặc sau đó."],
  DUPLICATE_SKU: [
    "Use one offer per SKU from each supplier.",
    "Chọn một báo giá cho mỗi SKU của từng nhà cung cấp.",
  ],
  OPEN_ITEMS: [
    "Resolve outstanding receipts, stock requests, returns and invoices first.",
    "Xử lý các phiếu nhập, yêu cầu tồn kho, trả hàng và hóa đơn còn mở.",
  ],
  BALANCE: [
    "The quantity exceeds the physical balance or the unreturned receipt.",
    "Số lượng vượt tồn thực tế hoặc số lượng chưa trả.",
  ],
  EXPIRED: ["Expired lots must be quarantined or rejected.", "Lô hết hạn phải cách ly hoặc từ chối."],
  LOT_CONFLICT: [
    "This lot already has a different SKU revision or expiry date.",
    "Lô này đã có phiên bản SKU hoặc hạn dùng khác.",
  ],
  CREDIT_INVALID: [
    "Check the linked return, billed units and remaining credit. Invoices with credits cannot be edited.",
    "Kiểm tra phiếu trả, số lượng đã lập hóa đơn và lượng được điều chỉnh. Không thể sửa hóa đơn đã liên kết điều chỉnh.",
  ],
  INSPECTION: ["Enter an inspection note for a rejected delivery.", "Nhập lý do từ chối nhận hàng."],
  OVER_RECEIPT: ["The quantity exceeds the outstanding packs.", "Số lượng vượt số gói còn phải nhận."],
  RETURN_INVALID: [
    "Select the posted receipt for this lot and enter a valid return quantity.",
    "Chọn phiếu nhập đã ghi sổ của lô này và nhập số lượng trả hợp lệ.",
  ],
  INVOICE_DUPLICATE: [
    "This supplier already has an invoice with this number.",
    "Số hóa đơn của nhà cung cấp đã tồn tại.",
  ],
  NO_PO_LINK: ["Link a dispatched purchase order.", "Liên kết đơn mua hàng đã gửi."],
  MISSING_EVIDENCE: [
    "Check the dispatch confirmation and source document.",
    "Kiểm tra xác nhận gửi đơn và chứng từ gốc.",
  ],
  SUPPLIER_MISMATCH: ["The supplier differs from the source document.", "Nhà cung cấp khác chứng từ gốc."],
  SKU_MISMATCH: ["The SKU does not match the purchase order.", "SKU không khớp đơn mua hàng."],
  PACK_MISMATCH: ["The pack conversion cannot be verified.", "Chưa xác minh được quy cách đóng gói."],
  QTY_OVER_PO: ["Billed packs exceed the purchase order.", "Số gói trên hóa đơn vượt số lượng đặt mua."],
  RETURN_PENDING: ["A stock request is awaiting approval.", "Yêu cầu tồn kho đang chờ phê duyệt."],
  QUARANTINE_PENDING: ["Quarantined packs cannot be billed.", "Không thể lập hóa đơn cho hàng cách ly."],
  QTY_OVER_RECEIPT: [
    "Billed packs exceed the accepted quantity.",
    "Số gói trên hóa đơn vượt số lượng đã nhận hợp lệ.",
  ],
  NO_ELIGIBLE_RECEIPT: [
    "Post an accepted receipt before reconciliation.",
    "Ghi sổ hàng đã nhận hợp lệ trước khi đối soát.",
  ],
  ALREADY_BILLED: [
    "These packs are already allocated to an accepted invoice.",
    "Số gói này đã được phân bổ cho hóa đơn đã chấp nhận.",
  ],
  UNIT_PRICE_VARIANCE: [
    "Check the net price per pack against the purchase order.",
    "Đối chiếu đơn giá trước thuế với đơn mua hàng.",
  ],
  TOTAL_VARIANCE: [
    "The invoice total differs from the order calculation.",
    "Tổng hóa đơn khác số tiền tính theo đơn mua hàng.",
  ],
}
