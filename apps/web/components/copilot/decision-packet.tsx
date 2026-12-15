"use client"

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
                {(item.skuCode || item.skuId)} × {item.qtyPacks} · {formatVnd(item.lineTotalVnd, locale)}
              </li>
            ))}
          </ul>
        </>
      )}

      {packet.shortfalls && packet.shortfalls.length > 0 && (
        <div className="stack">
          <strong>{t("Shortfalls", "Phần còn thiếu")}</strong>
          <ul>
            {packet.shortfalls.map((s) => (
              <li key={s.requestLineId}>{s.skuId}: {s.allocatedPacks}/{s.requestedPacks} ({t("short", "thiếu")} {s.shortfallPacks})</li>
            ))}
          </ul>
        </div>
      )}

      {!flags.isFeasible && packet.reasons.length > 0 && (
        <div className="stack">
          <strong>{t("Reasons & Next steps", "Lý do và bước tiếp theo")}</strong>
          <ul>
            {packet.reasons.map((r) => <li key={r}>{r}</li>)}
            {packet.nextSteps.map((step) => <li key={step}>{step}</li>)}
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
