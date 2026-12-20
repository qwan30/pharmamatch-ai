"use client"
import { useState } from "react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { AlertTriangle, ArrowUpRight, CheckCircle2, ClipboardCheck, Lock, ShieldAlert, XCircle } from "lucide-react"
import { z } from "zod"
import type {
  GateEvaluations,
  MatchCandidate,
  ReviewDecisionResult,
  ReviewTask,
  ReviewTaskDetail,
  RowCorrectionResult,
} from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { formatVnd } from "@/lib/design/money"
import { Badge, Button, Empty, Modal, PageHeader, Search, Status, Tabs } from "@/components/ui"
import { Results, useList, useResource, useSave } from "@/components/catalog/api"
import { DeliveryReviews } from "../documents/portal"
import { reason } from "@/components/catalog/reasons"
import { Back, Confirm, Grid } from "@/components/catalog/shared"
import "../catalog/catalog.css"
import "./review.css"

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

function candidateBlockingGates(candidate: MatchCandidate) {
  return GATE_KEYS.filter((k) => ["CONFLICT", "FAIL", "UNKNOWN"].includes(candidate.gates[k]))
}

export default function Review() {
  const { path, w, t } = useApp()
  const [, area, id, extra] = path.split("/")
  const canRead = !!(
    w.permissions?.includes("review.read") ||
    w.permissions?.includes("review.decide") ||
    w.permissions?.includes("review.apply")
  )
  if (!canRead) return <Empty title={t("Access restricted", "Không có quyền truy cập")} />
  if (area === "review" && !extra) {
    if (!id) return <ReviewQueue />
    if (z.uuid().safeParse(id).success) return <ReviewTaskView id={id} />
  }
  return (
    <Empty title={t("Page not found", "Không tìm thấy trang")}>
      <Link className="link" href="/review">
        {t("Review queue", "Cần xem xét")}
      </Link>
    </Empty>
  )
}

function ReviewQueue() {
  const { t, date, w } = useApp()
  const params = useSearchParams()
  const initialDoc = params?.get("documentId") ?? ""
  const [status, setStatus] = useState("")
  const [assignedToMe, setAssignedToMe] = useState(false)
  const [searchInput, setSearchInput] = useState("")
  const [q, setQ] = useState("")
  const [documentId, setDocumentId] = useState(z.uuid().safeParse(initialDoc).success ? initialDoc : "")

  const filters = {
    status,
    documentId,
    assignedToMe: assignedToMe ? "true" : "",
    q,
  }
  const reset = () => {
    setStatus("")
    setAssignedToMe(false)
    setSearchInput("")
    setQ("")
    setDocumentId("")
  }

  return (
    <>
      <PageHeader
        title={t("Review queue", "Hàng đợi kiểm duyệt")}
        subtitle={t(
          "Claim unresolved rows, repair OCR evidence, and confirm identity-safe matches (zero override on conflicts).",
          "Nhận duyệt dòng chưa khớp, sửa bằng chứng OCR và xác nhận đối khớp an toàn (không ghi đè xung đột).",
        )}
      />

      {!documentId && w.permissions?.includes("review.decide") && <DeliveryReviews />}
      <Tabs
        value={status}
        onChange={setStatus}
        items={[
          { value: "", label: t("All", "Tất cả") },
          { value: "OPEN", label: t("Open", "Đang mở") },
          { value: "IN_PROGRESS", label: t("In progress", "Đang kiểm duyệt") },
          { value: "RESOLVED_MATCH", label: t("Matched", "Đã khớp") },
          { value: "RESOLVED_EXCLUDED", label: t("Excluded", "Đã loại") },
          { value: "ESCALATED", label: t("Escalated", "Đã chuyển cấp") },
          { value: "SUPERSEDED", label: t("Superseded", "Đã thay thế") },
        ]}
      />

      <form
        className="rev-filters"
        onSubmit={(event) => {
          event.preventDefault()
          setQ(searchInput.trim())
        }}
      >
        <Search
          placeholder={t("Search filename, row key or reason…", "Tìm tệp, mã dòng hoặc lý do…")}
          value={searchInput}
          onChange={(val) => {
            setSearchInput(val)
            if (!val) setQ("")
          }}
        />
        <Button
          variant={assignedToMe ? "primary" : "outline"}
          aria-pressed={assignedToMe}
          onClick={() => setAssignedToMe(!assignedToMe)}
        >
          <ClipboardCheck />
          {t("Assigned to me", "Giao cho tôi")}
        </Button>
        <Button variant="outline" onClick={() => setQ(searchInput.trim())}>
          {t("Apply", "Lọc")}
        </Button>
      </form>

      {documentId && (
        <div className="row small muted">
          <span>
            {t("Filtered to document", "Đang lọc theo chứng từ")}: <code>{documentId}</code>
          </span>
          <Button size="sm" variant="ghost" onClick={() => setDocumentId("")}>
            {t("Clear", "Xóa lọc")}
          </Button>
        </div>
      )}

      <ReviewTable key={JSON.stringify(filters)} filters={filters} date={date} reset={reset} />
    </>
  )
}

function ReviewTable({
  filters,
  date,
  reset,
}: {
  filters: Record<string, string>
  date: (iso: string) => string
  reset: () => void
}) {
  const { t } = useApp()
  const query = useList<ReviewTask>("review/tasks", filters)
  const hasFilter = Object.values(filters).some(Boolean)

  return (
    <div className="rev-queue">
      <Results query={query}>
        <Grid
          name={t("Review tasks", "Tác vụ kiểm duyệt")}
          rows={query.rows}
          identify={(task) => task.id}
          columns={[
            [
              t("Document & row", "Chứng từ & dòng"),
              (task) => (
                <div>
                  <Link className="link rev-doc-link" href={"/review/" + task.id}>
                    {task.documentFilename}
                  </Link>
                  <div className="small muted rev-mono">
                    {task.sourceRowKey} · P{task.priority} · v{task.version}
                  </div>
                </div>
              ),
            ],
          [t("Status", "Trạng thái"), (task) => <Status value={task.status} />],
          [
            t("Claim lease", "Người giữ duyệt"),
            (task) =>
              task.claimedByName ? (
                <div>
                  <strong>{task.claimedByName}</strong>
                  <div className="small muted">{task.leaseUntil ? date(task.leaseUntil) : "—"}</div>
                </div>
              ) : (
                "—"
              ),
          ],
          [
            t("Reasons", "Lý do"),
            (task) =>
              task.reasonCodes.length ? (
                <div className="row">
                  {task.reasonCodes.map((code) => (
                    <span key={code} title={code}>
                      <Badge tone="warning">{reason(code, t) ?? code}</Badge>
                    </span>
                  ))}
                </div>
              ) : (
                "—"
              ),
          ],
          [t("Updated", "Cập nhật"), (task) => date(task.updatedAt)],
          [
            t("Action", "Thao tác"),
            (task) => (
              <Link className="link row rev-action" href={"/review/" + task.id}>
                {t("Review", "Kiểm duyệt")}
                <ArrowUpRight size={15} />
              </Link>
            ),
          ],
        ]}
        empty={
          <Empty
            title={
              hasFilter
                ? t("No review tasks match these filters", "Không có tác vụ duyệt nào khớp bộ lọc")
                : t("Review queue is clear", "Không còn tác vụ cần duyệt")
            }
          >
            {hasFilter && (
              <Button variant="outline" onClick={reset}>
                {t("Reset filters", "Đặt lại bộ lọc")}
              </Button>
            )}
          </Empty>
        }
      />
      {query.pager}
      </Results>
    </div>
  )
}

function ReviewTaskView({ id }: { id: string }) {
  const { t, w, actor, locale, date, notify } = useApp()
  const query = useResource<ReviewTaskDetail>("review/tasks/" + id)
  const { save, pending, feedback } = useSave()
  const [confirmSku, setConfirmSku] = useState<MatchCandidate | null>(null)
  const [excludeOpen, setExcludeOpen] = useState(false)
  const [escalateOpen, setEscalateOpen] = useState(false)

  const detail = query.data?.data
  const task = detail?.task
  const doc = detail?.document
  const row = detail?.row
  const canDecide = !!w.permissions?.includes("review.decide")
  const isTerminal = !!task && ["RESOLVED_MATCH", "RESOLVED_EXCLUDED", "SUPERSEDED"].includes(task.status)
  const claimedByMe = !!task && task.claimedBy === actor.id && task.status === "IN_PROGRESS"
  const claimedByOther = !!task && !!task.claimedBy && task.claimedBy !== actor.id && task.status === "IN_PROGRESS"
  const canEdit = canDecide && claimedByMe && !isTerminal

  async function claimTask() {
    if (!task) return
    const result = await save<ReviewTask>({
      path: "review/tasks/" + task.id + "/claim",
      version: task.version,
      body: { leaseMinutes: 15 },
    })
    if (result) notify(t("Task claimed for 15 minutes.", "Đã nhận duyệt trong 15 phút."))
  }

  return (
    <>
      <Back href="/review">{t("Review queue", "Hàng đợi kiểm duyệt")}</Back>
      <Results query={query}>
        {detail && task && doc && row && (
          <>
            <PageHeader
              title={doc.filename + " · " + task.sourceRowKey}
              subtitle={
                <span>
                  <Link className="link" href={"/documents/" + doc.id}>
                    {t("Document", "Chứng từ")} {doc.id.slice(0, 8)}…
                  </Link>{" "}
                  · {t("Revision", "Phiên bản dòng")} #{row.revisionNo} · v{task.version}{" "}
                  <Status value={task.status} />
                </span>
              }
            >
              {canDecide && !isTerminal && !claimedByMe && (
                <Button disabled={pending} onClick={() => void claimTask()}>
                  <Lock />
                  {t("Claim task (15m)", "Nhận duyệt (15 phút)")}
                </Button>
              )}
              {canEdit && (
                <>
                  <Confirm
                    label={t("Release claim", "Trả lại hàng đợi")}
                    target={task.sourceRowKey}
                    path={"review/tasks/" + task.id + "/release"}
                    version={task.version}
                    description={t(
                      "Release your 15-minute lease so another reviewer can claim this row.",
                      "Giải phóng phiên giữ 15 phút để người kiểm duyệt khác có thể nhận dòng này.",
                    )}
                    reason
                  />
                  <Button variant="outline" disabled={pending} onClick={() => setExcludeOpen(true)}>
                    <XCircle />
                    {t("Exclude row", "Loại dòng")}
                  </Button>
                  <Button variant="outline" disabled={pending} onClick={() => setEscalateOpen(true)}>
                    <AlertTriangle />
                    {t("Escalate", "Chuyển cấp")}
                  </Button>
                </>
              )}
            </PageHeader>

            {feedback}

            {claimedByOther && (
              <div role="alert" className="notice warning row">
                <Lock size={17} aria-hidden="true" />
                <span>
                  {t("Currently claimed by", "Đang được giữ duyệt bởi")} <strong>{task.claimedByName}</strong>
                  {task.leaseUntil ? ` · ${t("lease until", "đến")} ${date(task.leaseUntil)}` : ""}.{" "}
                  {t(
                    "Concurrent edits are blocked by CAS lease fencing.",
                    "Chỉnh sửa đồng thời bị chặn bởi cơ chế khóa lease CAS.",
                  )}
                </span>
              </div>
            )}

            {!claimedByMe && !claimedByOther && canDecide && !isTerminal && (
              <div role="status" className="notice">
                {t(
                  "Claim this task first to edit extracted fields, rematch, confirm a match, or exclude the row.",
                  "Hãy nhận duyệt tác vụ này trước khi sửa dữ liệu trích xuất, đối khớp lại, xác nhận khớp hoặc loại dòng.",
                )}
              </div>
            )}

            <section className="rev-workbench" aria-label={t("Review workspace", "Không gian kiểm duyệt")}>
              <div className="panel stack rev-pane">
                <h3>{t("Source evidence", "Bằng chứng nguồn")}</h3>
                <dl className="master-details">
                  <div>
                    <dt>{t("Raw product text", "Tên gốc trên chứng từ")}</dt>
                    <dd>{row.rawName || "—"}</dd>
                  </div>
                  <div>
                    <dt>{t("Ingredients & strengths", "Hoạt chất & hàm lượng")}</dt>
                    <dd>
                      {[...row.ingredientsRaw, ...row.strengthRaw].filter(Boolean).join(" · ") || "—"}
                    </dd>
                  </div>
                  <div>
                    <dt>{t("Form / Pack / Manufacturer", "Dạng / Quy cách / NSX")}</dt>
                    <dd>{[row.dosageForm, row.packRaw, row.manufacturer].filter(Boolean).join(" · ") || "—"}</dd>
                  </div>
                  <div>
                    <dt>{t("Qty & unit price", "SL & đơn giá")}</dt>
                    <dd className="numeric">
                      {row.qtyPacks ?? "—"} · {row.unitPriceVnd ? formatVnd(row.unitPriceVnd, locale) : "—"}
                    </dd>
                  </div>
                </dl>

                {row.lineTotalVnd != null && (
                  <p className="numeric">
                    {t("Source line total", "Thành tiền trên chứng từ")} · {formatVnd(row.lineTotalVnd, locale)}
                  </p>
                )}
                {row.issues.length > 0 && (
                  <div className="notice warning stack" role="status" data-testid="row-hold">
                    <strong>{t("Resolve before matching", "Cần xử lý trước khi đối khớp")}</strong>
                    {[...new Set(row.issues)].map((code) => (
                      <div key={code}>{reason(code, t) ?? code}</div>
                    ))}
                  </div>
                )}
                <h4>{t("Evidence anchors", "Neo bằng chứng")}</h4>
                {detail.evidenceAnchors.length ? (
                  detail.evidenceAnchors.map((anchor) => (
                    <div className="rev-anchor" key={anchor.evidenceId}>
                      <div className="between small">
                        <strong>{anchor.evidenceId}</strong>
                        <Badge tone="neutral">{anchor.sourceType}</Badge>
                      </div>
                      <div className="small muted">
                        {[
                          anchor.pageNo != null ? `${t("Page", "Trang")} ${anchor.pageNo}` : null,
                          anchor.sheetName ? `${t("Sheet", "Trang tính")} ${anchor.sheetName}` : null,
                          anchor.cellRef ? `${t("Cell", "Ô")} ${anchor.cellRef}` : null,
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      </div>
                      <p className="rev-mono">{anchor.rawText}</p>
                    </div>
                  ))
                ) : (
                  <p className="small muted">{t("No evidence anchors attached.", "Chưa có neo bằng chứng.")}</p>
                )}

                {detail.revisions.length > 0 && (
                  <div className="stack">
                    <h4>{t("Immutable row revisions", "Lịch sử phiên bản dòng")}</h4>
                    {detail.revisions.map((rev) => (
                      <div className="rev-anchor small" key={rev.revisionNo}>
                        <strong>
                          #{rev.revisionNo} · {rev.provenance}
                        </strong>
                        <span>{rev.rawName || "—"}</span>
                        <span className="muted">
                          {[...rev.strengthRaw, rev.dosageForm, rev.packRaw, rev.manufacturer]
                            .filter(Boolean)
                            .join(" · ") || "—"}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="panel stack rev-pane">
                <h3>{t("Correct evidence & rematch", "Sửa bằng chứng & đối khớp lại")}</h3>
                <p className="small muted">
                  {t(
                    "Repair mistaken OCR/extraction fields from original evidence to create an immutable row revision and re-run G01–G11 gates.",
                    "Sửa trường OCR/trích xuất sai dựa trên bằng chứng gốc để tạo phiên bản dòng bất biến và chạy lại cổng G01–G11.",
                  )}
                </p>
                <form
                  key={task.version + "-" + row.revisionNo}
                  className="stack"
                  onSubmit={async (event) => {
                    event.preventDefault()
                    if (!canEdit) return
                    const fd = new FormData(event.currentTarget)
                    const str = (k: string) => String(fd.get(k) ?? "").trim()
                    const splitList = (k: string) =>
                      str(k)
                        .split(",")
                        .map((s) => s.trim())
                        .filter(Boolean)
                    const qtyRaw = str("qtyPacks")
                    const result = await save<RowCorrectionResult>({
                      path: "review/tasks/" + task.id + "/correct",
                      version: task.version,
                      body: {
                        rawName: str("rawName") || null,
                        ingredientsRaw: splitList("ingredientsRaw"),
                        strengthRaw: splitList("strengthRaw"),
                        dosageForm: str("dosageForm") || null,
                        manufacturer: str("manufacturer") || null,
                        packRaw: str("packRaw") || null,
                        qtyPacks: qtyRaw ? Number(qtyRaw) : null,
                        unitPriceVnd: str("unitPriceVnd") || null,
                        priceBasis: str("unitPriceVnd") ? (row.priceBasis ?? "NET") : null,
                        evidenceIds: row.evidenceIds,
                        reason: str("reason"),
                        triggerRematch: fd.get("triggerRematch") === "on",
                      },
                    })
                    if (result) notify(t("Row revision saved.", "Đã lưu phiên bản dòng mới."))
                  }}
                >
                  <label className="field">
                    {t("Product text", "Tên sản phẩm")}
                    <input name="rawName" defaultValue={row.rawName ?? ""} disabled={!canEdit || pending} maxLength={240} />
                  </label>
                  <div className="fields">
                    <label className="field">
                      {t("Ingredients (comma-separated)", "Hoạt chất (cách bởi dấu phẩy)")}
                      <input
                        name="ingredientsRaw"
                        defaultValue={row.ingredientsRaw.join(", ")}
                        disabled={!canEdit || pending}
                        maxLength={240}
                      />
                    </label>
                    <label className="field">
                      {t("Strengths (e.g. 500 mg)", "Hàm lượng (vd: 500 mg)")}
                      <input
                        name="strengthRaw"
                        defaultValue={row.strengthRaw.join(", ")}
                        disabled={!canEdit || pending}
                        maxLength={160}
                      />
                    </label>
                  </div>
                  <div className="fields">
                    <label className="field">
                      {t("Dosage form", "Dạng bào chế")}
                      <input name="dosageForm" defaultValue={row.dosageForm ?? ""} disabled={!canEdit || pending} maxLength={80} />
                    </label>
                    <label className="field">
                      {t("Manufacturer", "Nhà sản xuất")}
                      <input name="manufacturer" defaultValue={row.manufacturer ?? ""} disabled={!canEdit || pending} maxLength={120} />
                    </label>
                  </div>
                  <div className="fields">
                    <label className="field">
                      {t("Pack", "Quy cách")}
                      <input name="packRaw" defaultValue={row.packRaw ?? ""} disabled={!canEdit || pending} maxLength={120} />
                    </label>
                    <label className="field">
                      {t("Qty (packs)", "Số lượng (hộp)")}
                      <input
                        type="number"
                        name="qtyPacks"
                        min={1}
                        max={2147483647}
                        defaultValue={row.qtyPacks ?? ""}
                        disabled={!canEdit || pending}
                      />
                    </label>
                  </div>
                  <label className="field">
                    {t("Unit price (integer VND)", "Đơn giá (số nguyên VND)")}
                    {!row.priceBasis && (
                      <span className="small muted">
                        {t("Enter a price only if the source confirms the net amount.", "Chỉ nhập khi chứng từ xác nhận đơn giá trước thuế.")}
                      </span>
                    )}
                    <input
                      name="unitPriceVnd"
                      inputMode="numeric"
                      defaultValue={row.priceBasis ? (row.unitPriceVnd ?? "") : ""}
                      disabled={!canEdit || pending}
                      pattern="0|[1-9][0-9]{0,18}"
                      maxLength={19}
                    />
                  </label>
                  <label className="field">
                    {t("Correction reason", "Lý do chỉnh sửa")}
                    <input name="reason" required disabled={!canEdit || pending} maxLength={240} />
                  </label>
                  <label className="row small">
                    <input type="checkbox" name="triggerRematch" defaultChecked disabled={!canEdit || pending} />
                    {t("Re-run hybrid matching & G01–G11 gates after saving", "Chạy lại đối khớp lai & cổng G01–G11 sau khi lưu")}
                  </label>
                  <Button type="submit" disabled={!canEdit || pending}>
                    {t("Save correction", "Lưu chỉnh sửa")}
                  </Button>
                </form>
              </div>

              <div className="panel stack rev-pane">
                <h3>{t("Candidate SKUs & G01–G11 gates", "Ứng viên SKU & cổng G01–G11")}</h3>
                {detail.matchCandidates.length ? (
                  detail.matchCandidates.map((candidate, idx) => {
                    const gates = row.issues.length && candidate.gates.G11 === "PASS"
                      ? { ...candidate.gates, G11: "UNKNOWN" as const }
                      : candidate.gates
                    const blocked = candidateBlockingGates({ ...candidate, gates })
                    const hasConflict = blocked.length > 0
                    return (
                      <div
                        className="rev-candidate"
                        data-blocked={hasConflict}
                        key={candidate.skuId + "-" + candidate.skuRevisionId}
                      >
                        <div className="between">
                          <div className="row">
                            <Badge tone="neutral">#{idx + 1}</Badge>
                            <Link className="link" href={"/catalog/" + candidate.skuId}>
                              {candidate.skuCode} · {candidate.brand}
                            </Link>
                          </div>
                          <span className="small muted numeric">
                            RRF {(candidate.rrfScoreBps / 100).toFixed(1)}
                          </span>
                        </div>
                        <div className="rev-gates">
                          {GATE_KEYS.map((gate) => (
                            <Badge key={gate} tone={gateTone(gates[gate])}>
                              {gate}:{gates[gate]}
                            </Badge>
                          ))}
                        </div>
                        {hasConflict ? (
                          <div className="notice danger small row">
                            <ShieldAlert size={15} aria-hidden="true" />
                            <span>
                              <strong>{t("Blocked by identity gate", "Bị chặn bởi cổng định danh")}:</strong>{" "}
                              {blocked.join(", ")} —{" "}
                              {t(
                                "zero override allowed; correct evidence and rematch.",
                                "không cho phép ghi đè; hãy sửa bằng chứng và đối khớp lại.",
                              )}
                            </span>
                          </div>
                        ) : (
                          <div className="actions">
                            <Button
                              variant="approve"
                              size="sm"
                              disabled={!canEdit || pending}
                              onClick={() => setConfirmSku(candidate)}
                            >
                              <CheckCircle2 />
                              {t("Confirm match", "Xác nhận khớp")}
                            </Button>
                          </div>
                        )}
                      </div>
                    )
                  })
                ) : (
                  <Empty title={t("No candidates found", "Không tìm thấy ứng viên SKU")} />
                )}
              </div>
            </section>

            <section className="panel stack">
              <h2>{t("Review audit trail", "Nhật ký thao tác kiểm duyệt")}</h2>
              <Grid
                name={t("Review actions", "Thao tác kiểm duyệt")}
                rows={detail.actions}
                identify={(a) => a.id}
                columns={[
                  [t("Action", "Thao tác"), (a) => <Status value={a.actionType} />],
                  [t("Reason", "Lý do"), (a) => a.reason],
                  [
                    t("Selected SKU", "SKU đã chọn"),
                    (a) =>
                      a.selectedSkuId ? (
                        <Link className="link" href={"/catalog/" + a.selectedSkuId}>
                          {a.selectedSkuId.slice(0, 8)}…
                        </Link>
                      ) : (
                        "—"
                      ),
                  ],
                  [t("Time", "Thời điểm"), (a) => date(a.createdAt)],
                ]}
                empty={<Empty title={t("No review actions yet", "Chưa có thao tác kiểm duyệt nào")} />}
              />
            </section>

            {confirmSku && (
              <Modal
                open
                onClose={() => !pending && setConfirmSku(null)}
                title={t("Confirm SKU match", "Xác nhận khớp SKU")}
                description={confirmSku.skuCode + " · " + confirmSku.brand}
              >
                <form
                  className="stack"
                  onSubmit={async (event) => {
                    event.preventDefault()
                    const fd = new FormData(event.currentTarget)
                    const result = await save<ReviewDecisionResult>({
                      path: "review/tasks/" + task.id + "/decide",
                      version: task.version,
                      body: {
                        decision: "CONFIRM_MATCH",
                        skuId: confirmSku.skuId,
                        reason: String(fd.get("reason") ?? "").trim(),
                      },
                    })
                    if (result) {
                      setConfirmSku(null)
                      notify(t("Match confirmed.", "Đã xác nhận khớp SKU."))
                    }
                  }}
                >
                  <label className="field">
                    {t("Confirmation reason", "Lý do xác nhận")}
                    <input name="reason" required maxLength={240} />
                  </label>
                  {feedback}
                  <div className="actions">
                    <Button variant="outline" disabled={pending} onClick={() => setConfirmSku(null)}>
                      {t("Cancel", "Hủy")}
                    </Button>
                    <Button variant="approve" type="submit" disabled={pending}>
                      {t("Confirm match", "Xác nhận khớp")}
                    </Button>
                  </div>
                </form>
              </Modal>
            )}

            {excludeOpen && (
              <Modal
                open
                onClose={() => !pending && setExcludeOpen(false)}
                title={t("Exclude row", "Loại dòng khỏi chứng từ")}
                description={task.sourceRowKey}
              >
                <form
                  className="stack"
                  onSubmit={async (event) => {
                    event.preventDefault()
                    const fd = new FormData(event.currentTarget)
                    const result = await save<ReviewDecisionResult>({
                      path: "review/tasks/" + task.id + "/decide",
                      version: task.version,
                      body: {
                        decision: "EXCLUDE_ROW",
                        exclusionCode: String(fd.get("exclusionCode") ?? "OUT_OF_CATALOG"),
                        reason: String(fd.get("reason") ?? "").trim(),
                      },
                    })
                    if (result) {
                      setExcludeOpen(false)
                      notify(t("Row excluded.", "Đã loại bỏ dòng."))
                    }
                  }}
                >
                  <label className="field">
                    {t("Exclusion code", "Mã loại bỏ")}
                    <select name="exclusionCode" defaultValue="OUT_OF_CATALOG">
                      <option value="OUT_OF_CATALOG">{t("Out of catalog", "Ngoài danh mục")}</option>
                      <option value="DUPLICATE_ROW">{t("Duplicate row", "Dòng trùng lặp")}</option>
                      <option value="NON_PRODUCT_LINE">{t("Non-product line", "Không phải dòng sản phẩm")}</option>
                      <option value="UNVERIFIABLE_EVIDENCE">{t("Unverifiable evidence", "Thiếu bằng chứng xác minh")}</option>
                    </select>
                  </label>
                  <label className="field">
                    {t("Reason", "Lý do")}
                    <input name="reason" required maxLength={240} />
                  </label>
                  {feedback}
                  <div className="actions">
                    <Button variant="outline" disabled={pending} onClick={() => setExcludeOpen(false)}>
                      {t("Cancel", "Hủy")}
                    </Button>
                    <Button variant="destructive" type="submit" disabled={pending}>
                      {t("Exclude row", "Loại dòng")}
                    </Button>
                  </div>
                </form>
              </Modal>
            )}

            {escalateOpen && (
              <Modal
                open
                onClose={() => !pending && setEscalateOpen(false)}
                title={t("Escalate review task", "Chuyển cấp tác vụ duyệt")}
                description={task.sourceRowKey}
              >
                <form
                  className="stack"
                  onSubmit={async (event) => {
                    event.preventDefault()
                    const fd = new FormData(event.currentTarget)
                    const result = await save<ReviewDecisionResult>({
                      path: "review/tasks/" + task.id + "/decide",
                      version: task.version,
                      body: {
                        decision: "ESCALATE",
                        reason: String(fd.get("reason") ?? "").trim(),
                      },
                    })
                    if (result) {
                      setEscalateOpen(false)
                      notify(t("Task escalated.", "Đã chuyển cấp tác vụ."))
                    }
                  }}
                >
                  <label className="field">
                    {t("Escalation reason", "Lý do chuyển cấp")}
                    <input name="reason" required maxLength={240} />
                  </label>
                  {feedback}
                  <div className="actions">
                    <Button variant="outline" disabled={pending} onClick={() => setEscalateOpen(false)}>
                      {t("Cancel", "Hủy")}
                    </Button>
                    <Button type="submit" disabled={pending}>
                      {t("Escalate", "Chuyển cấp")}
                    </Button>
                  </div>
                </form>
              </Modal>
            )}
          </>
        )}
      </Results>
    </>
  )
}
