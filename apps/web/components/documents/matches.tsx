"use client"
import Link from "next/link"
import { AlertTriangle, ShieldAlert, Zap } from "lucide-react"
import type { DocumentMatches, GateEvaluations, MatchCandidate, RowMatchResult } from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { Badge, Empty, Status } from "@/components/ui"
import { reason } from "@/components/catalog/reasons"

const GATE_KEYS: (keyof GateEvaluations)[] = [
  "G01",
  "G02",
  "G03",
  "G04",
  "G05",
  "G06",
  "G07",
  "G08",
  "G09",
  "G10",
  "G11",
]

function gateTone(val: string): "success" | "danger" | "warning" | "neutral" {
  if (val === "PASS") return "success"
  if (val === "CONFLICT" || val === "FAIL") return "danger"
  if (val === "UNKNOWN") return "warning"
  return "neutral"
}

function CandidateRow({ candidate, rank }: { candidate: MatchCandidate; rank: number }) {
  const { t } = useApp()
  const failedGates = GATE_KEYS.filter((k) => candidate.gates[k] === "CONFLICT" || candidate.gates[k] === "FAIL")
  const unknownGates = GATE_KEYS.filter((k) => candidate.gates[k] === "UNKNOWN")

  return (
    <div className="doc-candidate" data-blocked={failedGates.length > 0}>
      <div className="between">
        <div className="row">
          <Badge tone="neutral">#{rank}</Badge>
          <Link className="link" href={"/catalog/" + candidate.skuId}>
            {candidate.skuCode} · {candidate.brand}
          </Link>
          <span className="small muted">v{candidate.skuRevisionNo}</span>
          {candidate.exactMatch && (
            <Badge tone="success">
              <Zap size={12} aria-hidden="true" />
              {t("Exact verified", "Khớp mã xác minh")}
            </Badge>
          )}
        </div>
        <div className="row small muted numeric">
          <span>
            {t("Retrieval RRF", "Điểm truy hồi RRF")}: {(candidate.rrfScoreBps / 100).toFixed(1)}
          </span>
          <span>
            {t("Reranker (not probability)", "Xếp hạng lại (không phải xác suất)")}:{" "}
            {(candidate.rerankerScoreBps / 100).toFixed(1)}
          </span>
          {candidate.calibratedPBps !== null && (
            <span>
              {t("Calibrated p", "Xác suất hiệu chuẩn")}: {(candidate.calibratedPBps / 100).toFixed(2)}%
            </span>
          )}
        </div>
      </div>

      <div className="doc-gates" aria-label={t("Identity gates G01 to G11", "Cổng định danh G01 đến G11")}>
        {GATE_KEYS.map((gate) => (
          <Badge key={gate} tone={gateTone(candidate.gates[gate])}>
            {gate}:{candidate.gates[gate]}
          </Badge>
        ))}
      </div>

      {(failedGates.length > 0 || candidate.rejectionReasons.length > 0) && (
        <div className="notice danger small row">
          <ShieldAlert size={15} aria-hidden="true" />
          <div>
            <strong>{t("Blocked by identity rule", "Bị chặn bởi quy tắc định danh")}:</strong>{" "}
            {candidate.rejectionReasons
              .map((code) => (reason(code, t) ? `${reason(code, t)} (${code})` : code))
              .join(" · ") || failedGates.join(", ")}
          </div>
        </div>
      )}

      {failedGates.length === 0 && unknownGates.length > 0 && (
        <div className="small muted">
          {t("Unknown identity gates requiring review", "Cổng định danh chưa rõ cần kiểm duyệt")}:{" "}
          {unknownGates.join(", ")}
        </div>
      )}
    </div>
  )
}

function RowMatchCard({ row }: { row: RowMatchResult }) {
  const { t } = useApp()
  return (
    <div id={"row-" + row.rowId} tabIndex={-1} className="doc-match-row stack">
      <div className="between">
        <div className="row">
          <strong className="doc-hash">{row.sourceRowKey}</strong>
          <Status value={row.decision} />
          {row.usedExactFastPath && (
            <Badge tone="success">
              <Zap size={12} aria-hidden="true" />
              {t("Exact ID fast path", "Đường nhanh mã định danh")}
            </Badge>
          )}
          {row.usedSemanticRetrieval && (
            <Badge tone="ai">{t("Hybrid retrieval", "Truy hồi lai")}</Badge>
          )}
        </div>
        {row.selectedSkuId && (
          <Link className="link small" href={"/catalog/" + row.selectedSkuId}>
            {t("Matched SKU", "SKU đã khớp")} · {row.selectedSkuId.slice(0, 8)}…
          </Link>
        )}
      </div>

      <div className="small muted">
        {reason(row.decisionReason, t) ?? row.decisionReason}
        {row.reasonCodes.length > 0 && ` (${row.reasonCodes.join(", ")})`}
      </div>

      {row.candidates.length > 0 ? (
        <div className="stack">
          {row.candidates.map((candidate, idx) => (
            <CandidateRow
              key={candidate.skuId + "-" + candidate.skuRevisionId}
              candidate={candidate}
              rank={idx + 1}
            />
          ))}
        </div>
      ) : (
        <p className="small muted">{t("No catalog candidates met retrieval criteria.", "Không có ứng viên danh mục phù hợp.")}</p>
      )}
    </div>
  )
}

export function MatchesPanel({ data }: { data: DocumentMatches }) {
  const { t } = useApp()
  const { summary } = data
  return (
    <section className="panel stack" aria-label={t("Product matching & identity gates", "Đối khớp sản phẩm & cổng định danh")}>
      <div className="between">
        <div>
          <h2>{t("Product matching & identity gates", "Đối khớp sản phẩm & cổng định danh")}</h2>
          <p className="small muted">
            {t("Policy", "Chính sách")}: <strong>{data.policyVersion}</strong>
            {data.indexGeneration ? ` · ${t("Index", "Chỉ mục")}: ${data.indexGeneration}` : ""}
          </p>
        </div>
        <div className="row">
          <Badge tone={data.calibratedAutoEnabled ? "warning" : "neutral"}>
            {data.calibratedAutoEnabled
              ? t("Calibrated auto: ON", "Tự động hiệu chuẩn: BẬT")
              : t("Calibrated auto: OFF (exact verified only)", "Tự động hiệu chuẩn: TẮT (chỉ khớp mã xác minh)")}
          </Badge>
        </div>
      </div>

      {summary.retrievalDegraded && (
        <div role="status" className="notice warning row">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>
            {t(
              "Semantic vector index degraded or unavailable. Exact verified SQL path remains active; semantic rows routed for human review.",
              "Chỉ mục vector tạm gián đoạn. Đối khớp mã xác minh SQL vẫn hoạt động; các dòng ngữ nghĩa chuyển kiểm duyệt thủ công.",
            )}
          </span>
        </div>
      )}

      <div className="master-summary row numeric">
        <span>
          {t("Total rows", "Tổng dòng")} <strong>{summary.totalRows}</strong>
        </span>
        <span>
          {t("Exact auto", "Khớp tự động")} <strong>{summary.autoMatchedCount}</strong>
        </span>
        <span>
          {t("Needs review", "Cần xem xét")} <strong>{summary.needsReviewCount}</strong>
        </span>
        <span>
          {t("Conflicts blocked", "Xung đột bị chặn")} <strong>{summary.rejectedConflictCount}</strong>
        </span>
        <span>
          {t("Unmatched", "Chưa khớp")} <strong>{summary.unmatchedCount}</strong>
        </span>
      </div>

      {data.rows.length > 0 ? (
        <div className="stack">
          {data.rows.map((row) => (
            <RowMatchCard key={row.rowId} row={row} />
          ))}
        </div>
      ) : (
        <Empty title={t("No match decisions recorded yet", "Chưa có kết quả đối khớp nào")} />
      )}
    </section>
  )
}
