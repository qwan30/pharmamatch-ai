"use client"

import { RequestCheck } from "./weekly"
import Link from "next/link"
import { Badge, Status } from "@/components/ui"
import type { DecisionPacket } from "@/lib/core.generated"
import { formatVnd } from "@/lib/design/money"
import { useApp } from "@/lib/app"

const SAFE_EVIDENCE_RE =
  /^\/(catalog|inventory|offers|documents|review|purchase-requests|purchase-orders|warehouses|invoices)(\/|\?|$)/

export function analyzeDecisionPacketFlags(packet: DecisionPacket) {
  const safeEvidence = packet.evidenceRefs.filter((ref) => SAFE_EVIDENCE_RE.test(ref.href))
  return {
    isFeasible: packet.status === "FEASIBLE",
    viewOnlyMultiSupplier: packet.isMultiSupplier,
    partialRead: packet.truncated,
    canConfirmSingleDraft: packet.status === "FEASIBLE" && packet.draftEligible && !packet.isMultiSupplier,
    safeEvidenceCount: safeEvidence.length,
    droppedEvidenceCount: packet.evidenceRefs.length - safeEvidence.length,
  }
}

export function isStaleProposalState(state: string) {
  return state === "STALE" || state === "EXPIRED"
}

export function DecisionPacketCard({ packet }: { packet: DecisionPacket }) {
  const { t, locale, date } = useApp()
  const requests = new Set([...packet.allocations, ...(packet.shortfalls ?? [])].map(row => row.requestId))
  const flags = analyzeDecisionPacketFlags(packet)
  const safeRefs = packet.evidenceRefs.filter((ref) => SAFE_EVIDENCE_RE.test(ref.href))

  return (
    <section className="panel stack decision-packet" aria-label={t("Decision packet", "Gói quyết định thu mua")}>
      <div className="row">
        <h4>{t("Procurement Decision Packet", "Gói quyết định thu mua")}</h4>
        <Status value={packet.status} />
        <Status value={packet.certificate} />
        {flags.viewOnlyMultiSupplier && (
          <Badge tone="warning">{t("Multi-supplier · View only", "Nhiều nhà cung cấp · Chỉ xem xét")}</Badge>
        )}
      </div>

      <dl className="master-details">
        {packet.scope.warehouseId && (
          <div><dt>{t("Warehouse", "Kho")}</dt><dd className="break-all">{packet.scope.warehouseId}</dd></div>
        )}
        {packet.scope.weekStartVn && (
          <div><dt>{t("Quote week", "Tuần báo giá")}</dt><dd>{packet.scope.weekStartVn}</dd></div>
        )}
        <div><dt>{t("As of", "Thời điểm")}</dt><dd>{date(packet.asOf)}</dd></div>
        <div><dt>{t("Budget cap", "Ngân sách tối đa")}</dt><dd>{formatVnd(String(packet.budgetCapVnd), locale)}</dd></div>
        <div>
          <dt>{t("Records read", "Số hồ sơ đã đọc")}</dt>
          <dd>{packet.readCount} / {packet.permittedCount}</dd>
        </div>
        {packet.inventoryRevision && (
          <div><dt>{t("Inventory revision", "Phiên bản tồn kho")}</dt><dd className="break-all">{packet.inventoryRevision.slice(0, 12)}</dd></div>
        )}
      </dl>

      {flags.partialRead && (
        <p className="copilot-banner-warning" role="status">
          {t(
            "Partial bounded read (truncated=true): full weekly conclusion is blocked until scope is narrowed.",
            "Đọc giới hạn chưa đủ toàn tuần (truncated=true): chưa cho phép kết luận toàn tuần trước khi thu hẹp phạm vi.",
          )}
        </p>
      )}

      {flags.viewOnlyMultiSupplier && (
        <p className="copilot-banner-warning" role="status">
          {t(
            "View-only multi-supplier recommendation: Core will not auto-split or create combined POs without separate manual previews.",
            "Phương án nhiều nhà cung cấp chỉ để xem xét: hệ thống không tự tách đơn hoặc tạo nhiều PO cùng lúc.",
          )}
        </p>
      )}

      {flags.isFeasible && packet.totalVnd && packet.remainingBudgetVnd && (
        <>
          <dl className="master-details">
            <div><dt>{t("Total allocation", "Tổng phân bổ")}</dt><dd>{formatVnd(packet.totalVnd, locale)}</dd></div>
            <div><dt>{t("Remaining budget", "Ngân sách còn lại")}</dt><dd>{formatVnd(packet.remainingBudgetVnd, locale)}</dd></div>
          </dl>
          <ul>
            {packet.allocations.map((item) => (
              <li key={item.requestLineId + ":" + item.offerRevisionId}>
                {item.requestId?.slice(0, 8)} · {item.offerRevisionId.slice(0, 8)} · {t("Supplier", "Nhà cung cấp")} {item.supplierId.slice(0, 8)} · {(item.skuCode || item.skuId)} × {item.qtyPacks} · {formatVnd(item.lineTotalVnd, locale)} · {t("Usable base units", "Đơn vị cơ sở khả dụng")} {item.usableBaseUnits ?? "—"}
              </li>
            ))}
          </ul>
        </>
      )}

      {flags.isFeasible && <>
        <p>{t("Net demand is ranked by share filled per line, then lowest total. Stock is shown separately. Shared revisions combine minimum quantities, discounts, tax and freight once. Recalculate each request with the full cap and current offers before accepting in Buyer.", "Ưu tiên tỷ lệ đáp ứng nhu cầu ròng từng dòng, sau đó chọn tổng tiền thấp nhất. Tồn kho hiển thị riêng. Các dòng chung phiên bản báo giá gộp lượng tối thiểu, chiết khấu, thuế và phí vận chuyển một lần. Tính lại từng yêu cầu với toàn bộ hạn mức và báo giá hiện tại trước khi xác nhận tại Mua hàng.")}</p>
        {[...requests].map(id => id && <RequestCheck key={id} packet={packet} id={id} />)}
      </>}
      {packet.shortfalls && packet.shortfalls.length > 0 && (
        <div className="stack">
          <strong>{t("Shortfalls", "Phần còn thiếu")}</strong>
          <ul>
            {packet.shortfalls.map((s) => (
              <li key={s.requestLineId}>{s.requestId?.slice(0, 8)} · {s.skuId.slice(0, 8)}: {s.allocatedPacks}/{s.requestedPacks} ({t("short", "thiếu")} {s.shortfallPacks})</li>
            ))}
          </ul>
        </div>
      )}

      {!flags.isFeasible && packet.reasons.length > 0 && (
        <div className="stack">
          <strong>{t("Reasons & Next steps", "Lý do và bước tiếp theo")}</strong>
          <ul>
            {packet.reasons.map((r) => <li key={r}>{r}</li>)}
            <li>{packet.status === "FORBIDDEN" ? t("Check warehouse and read access.", "Kiểm tra kho và quyền đọc.") :
              packet.status === "CLARIFY" ? t("Select an open request and quote week.", "Chọn yêu cầu đang mở và tuần báo giá.") :
              t("Check applied quotes, delivery dates, availability, freight and budget, then narrow the scope and retry.", "Kiểm tra báo giá đã áp dụng, ngày giao, lượng hàng, phí vận chuyển và ngân sách, rồi thu hẹp phạm vi và thử lại.")}</li>
          </ul>
        </div>
      )}

      {safeRefs.length > 0 && (
        <ul>
          {safeRefs.map((ref) => (
            <li key={ref.href}>
              <Link className="link copilot-link" href={ref.href}>{ref.label}</Link> · {date(ref.asOf)}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
