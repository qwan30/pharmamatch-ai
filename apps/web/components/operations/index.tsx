"use client"
import { useState } from "react"
import { useSearchParams } from "next/navigation"
import { TracePanel } from "./trace"
import Link from "next/link"
import { ArrowUpRight, AlertTriangle } from "lucide-react"
import { z } from "zod"
import type { AiUsageSummary, Job, JobDetail } from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { Badge, Button, Empty, PageHeader, Search, Status, Tabs } from "@/components/ui"
import { Results, useList, useResource } from "@/components/catalog/api"
import { Back, Confirm, Grid } from "@/components/catalog/shared"
import { reason } from "@/components/catalog/reasons"
import { EvaluationDetail, EvaluationRuns } from "./evaluations"
import "../catalog/catalog.css"
import "./operations.css"

const JOB_STAGES = [
  "DOCUMENT_SCAN",
  "DOCUMENT_EXTRACT",
  "MATCH_ROWS",
  "CATALOG_INDEX_REBUILD",
  "DOCUMENT_PARSE_CHUNK",
  "DOCUMENT_EXTRACT_CHUNK",
  "DOCUMENT_MATCH_CHUNK",
  "DOCUMENT_FINALIZE",
  "CATALOG_IMPORT",
  "INDEX_BATCH",
  "INDEX_PROMOTE",
  "REPORT_EXPORT",
  "EVAL_SHARD",
] as const

function isJobActive(state: string) {
  return ["PENDING", "RUNNING", "RETRY_WAIT"].includes(state)
}

export default function Operations() {
  const { path, w, t } = useApp()
  const [, area, sub, id, extra] = path.split("/")
  if (area === "operations" && sub === "evaluations") {
    if (!w.permissions?.includes("evaluation.manage")) {
      return <Empty title={t("Access restricted", "Không có quyền truy cập")} />
    }
    if (!id && extra === undefined) return <EvaluationRuns />
    if (extra === undefined && z.uuid().safeParse(id).success) return <EvaluationDetail id={id} />
    return <Empty title={t("Page not found", "Không tìm thấy trang")} />
  }
  const canInspect = !!(w.permissions?.includes("job.inspect") || w.permissions?.includes("job.retry"))
  if (!canInspect) return <Empty title={t("Access restricted", "Không có quyền truy cập")} />
  if (area === "operations" && sub === "jobs" && !extra) {
    if (!id) return <JobsInbox />
    if (z.uuid().safeParse(id).success) return <JobDetailView id={id} />
  }
  return (
    <Empty title={t("Page not found", "Không tìm thấy trang")}>
      <Link className="link" href="/operations/jobs">
        {t("Processing jobs", "Tác vụ xử lý")}
      </Link>
    </Empty>
  )
}

function JobsInbox() {
  const { t, w, date } = useApp()
  const requestedJob = useSearchParams()?.get("job")
  const initialJob = z.uuid().safeParse(requestedJob).success ? requestedJob : null
  const [stateFilter, setStateFilter] = useState("")
  const [stage, setStage] = useState("")
  const [entityInput, setEntityInput] = useState("")
  const [searchQuery, setSearchQuery] = useState("")

  const exactUuid = z.uuid().safeParse(searchQuery).success ? searchQuery : ""
  const filters = { state: stateFilter, stage, entityId: exactUuid }
  const canReadDocs = !!(w.permissions?.includes("document.read") || w.permissions?.includes("document.upload"))
  const reset = () => {
    setStateFilter("")
    setStage("")
    setEntityInput("")
    setSearchQuery("")
  }

  return (
    <>
      <PageHeader
        title={t("Processing jobs", "Tác vụ xử lý")}
        subtitle={t(
          "Find an AI trace or inspect the processing queue · UTC+7",
          "Tra cứu dấu vết AI hoặc kiểm tra hàng đợi xử lý · UTC+7",
        )}
      />

      {w.permissions?.includes("job.inspect") && (
        <TracePanel key={w.id + (initialJob ?? "")} initialJob={initialJob} />
      )}

      <Tabs
        value={stateFilter}
        onChange={setStateFilter}
        items={[
          { value: "", label: t("All", "Tất cả") },
          { value: "PENDING", label: t("Pending", "Đang chờ") },
          { value: "RUNNING", label: t("Running", "Đang chạy") },
          { value: "RETRY_WAIT", label: t("Retry wait", "Chờ thử lại") },
          { value: "SUCCEEDED", label: t("Completed", "Hoàn thành") },
          { value: "DEAD_LETTER", label: t("Dead letter", "Thất bại (DLQ)") },
          { value: "CANCELLED", label: t("Cancelled", "Đã hủy") },
        ]}
      />

      <form
        className="ops-filters"
        onSubmit={(event) => {
          event.preventDefault()
          setSearchQuery(entityInput.trim())
        }}
      >
        <Search
          placeholder={t("Entity ID or text on this page…", "Mã thực thể hoặc nội dung trang này…")}
          value={entityInput}
          onChange={(value) => {
            setEntityInput(value)
            if (!value) setSearchQuery("")
          }}
        />
        <select
          aria-label={t("Stage", "Giai đoạn")}
          value={stage}
          onChange={(event) => setStage(event.target.value)}
        >
          <option value="">{t("All stages", "Tất cả giai đoạn")}</option>
          {JOB_STAGES.map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>
        <Button type="submit" variant="outline">
          {t("Apply", "Lọc")}
        </Button>
      </form>

      <JobsTable
        key={JSON.stringify({ ...filters, searchQuery })}
        filters={filters}
        searchQuery={exactUuid ? "" : searchQuery}
        canReadDocs={canReadDocs}
        date={date}
        reset={reset}
      />
      {w.permissions?.includes("audit.read") && <AiUsagePanel />}
    </>
  )
}

function AiUsagePanel() {
  const { t, date } = useApp()
  const usageQuery = useResource<AiUsageSummary>("ai/usage")
  const usage = usageQuery.data?.data
  const consumed = usage ? usage.usedInputTokens + usage.usedOutputTokens + usage.reservedTokens : 0
  const pct = usage && usage.dailyTokenCap > 0 ? Math.min(100, Math.round((consumed / usage.dailyTokenCap) * 100)) : 0

  return (
    <section className="panel stack" aria-label={t("Daily AI token budget", "Ngân sách token AI hằng ngày")}>
      <div className="between">
        <div>
          <h2>{t("Daily AI token budget", "Ngân sách token AI hằng ngày")}</h2>
          {usage && (
            <p className="small muted">
              {usage.day} · {usage.totalCalls} {t("calls", "lượt gọi")} · $
              {(usage.estimatedCostMicroUsd / 1_000_000).toFixed(4)} {t("estimated", "ước tính")}
            </p>
          )}
        </div>
        {usage && (
          <Badge tone={pct >= 90 ? "warning" : "ai"}>
            {pct}% {t("of daily cap", "hạn mức ngày")}
          </Badge>
        )}
      </div>
      <Results query={usageQuery}>
        {usage && (
          <>
            <div
              className="ops-budget-track"
              role="progressbar"
              aria-label={t("Daily token usage", "Mức dùng token trong ngày")}
              aria-valuenow={consumed}
              aria-valuemin={0}
              aria-valuemax={usage.dailyTokenCap}
            >
              <div className="ops-budget-fill" style={{ width: pct + "%" }} />
            </div>
            <div className="ops-metrics">
              <div className="ops-metric">
                <div className="ops-metric-inner">
                  <span className="small muted">{t("Daily cap", "Hạn mức ngày")}</span>
                  <span className="ops-metric-value">{usage.dailyTokenCap.toLocaleString("en-US")}</span>
                </div>
              </div>
              <div className="ops-metric">
                <div className="ops-metric-inner">
                  <span className="small muted">{t("Used tokens", "Đã dùng")}</span>
                  <span className="ops-metric-value">
                    {(usage.usedInputTokens + usage.usedOutputTokens).toLocaleString("en-US")}
                  </span>
                </div>
              </div>
              <div className="ops-metric">
                <div className="ops-metric-inner">
                  <span className="small muted">{t("Reserved", "Đang giữ chỗ")}</span>
                  <span className="ops-metric-value">{usage.reservedTokens.toLocaleString("en-US")}</span>
                </div>
              </div>
              <div className="ops-metric">
                <div className="ops-metric-inner">
                  <span className="small muted">{t("Remaining", "Còn lại")}</span>
                  <span className="ops-metric-value">{usage.remainingTokens.toLocaleString("en-US")}</span>
                </div>
              </div>
            </div>
            <Grid
              name={t("AI usage events", "Nhật ký sử dụng AI")}
              rows={usage.events}
              identify={(ev) => ev.id}
              columns={[
                [t("Stage", "Giai đoạn"), (ev) => ev.stage],
                [t("Provider / Model", "Nhà cung cấp / Mô hình"), (ev) => `${ev.provider} · ${ev.model}`],
                [t("Status", "Trạng thái"), (ev) => <Status value={ev.status} />],
                [
                  t("Tokens (in/out)", "Token (vào/ra)"),
                  (ev) => `${ev.inputTokens.toLocaleString("en-US")} / ${ev.outputTokens.toLocaleString("en-US")}`,
                ],
                [
                  t("Recovery", "Phục hồi"),
                  (ev) => (
                    <div className="row">
                      {ev.repairUsed && <Badge tone="warning">{t("Repair", "Sửa lược đồ")}</Badge>}
                      {ev.fallbackUsed && <Badge tone="ai">{t("Fallback", "Dự phòng")}</Badge>}
                      {!ev.repairUsed && !ev.fallbackUsed && "—"}
                    </div>
                  ),
                ],
                [t("Latency", "Độ trễ"), (ev) => `${ev.latencyMs} ms`],
                [t("Recorded", "Thời điểm"), (ev) => date(ev.createdAt)],
              ]}
              empty={<Empty title={t("No AI model calls recorded today", "Chưa ghi nhận lượt gọi AI nào hôm nay")} />}
            />
          </>
        )}
      </Results>
    </section>
  )
}

function JobsTable({
  filters,
  searchQuery,
  canReadDocs,
  date,
  reset,
}: {
  filters: Record<string, string>
  searchQuery: string
  canReadDocs: boolean
  date: (iso: string) => string
  reset: () => void
}) {
  const { t } = useApp()
  const query = useList<Job>("jobs", filters, (state) => {
    const rows = state.state.data?.data ?? []
    return rows.some((row) => isJobActive(row.state)) ? 3000 : false
  })
  const q = searchQuery.toLowerCase()
  const rows = q
    ? query.rows.filter((row) =>
        [row.entityId, row.id, row.stage, row.lastErrorCode ?? ""].some((v) => v.toLowerCase().includes(q)),
      )
    : query.rows
  const hasFilter = Object.values(filters).some(Boolean) || !!q

  const summary = [
    { label: t("Active (page)", "Đang hoạt động"), value: rows.filter((r) => isJobActive(r.state)).length },
    { label: t("Completed (page)", "Hoàn thành"), value: rows.filter((r) => r.state === "SUCCEEDED").length },
    { label: t("Dead letter (page)", "Thất bại (DLQ)"), value: rows.filter((r) => r.state === "DEAD_LETTER").length },
    { label: t("Cancelled (page)", "Đã hủy"), value: rows.filter((r) => r.state === "CANCELLED").length },
  ]

  return (
    <Results query={query}>
      <div className="ops-metrics" aria-label={t("Current page job counts", "Số lượng tác vụ trang hiện tại")}>
        {summary.map((item) => (
          <div className="ops-metric" key={item.label}>
            <div className="ops-metric-inner">
              <span className="small muted">{item.label}</span>
              <span className="ops-metric-value">{item.value}</span>
            </div>
          </div>
        ))}
      </div>

      <Grid
        name={t("Processing jobs", "Tác vụ xử lý")}
        rows={rows}
        identify={(job) => job.id}
        columns={[
          [
            t("Stage & job", "Giai đoạn & tác vụ"),
            (job) => (
              <>
                <Link className="link" href={"/operations/jobs/" + job.id}>
                  {job.stage}
                </Link>
                <div className="small muted ops-mono">
                  {job.id.slice(0, 8)}… · {job.queue} · gen {job.generation}
                </div>
              </>
            ),
          ],
          [
            t("Entity", "Thực thể"),
            (job) =>
              job.entityType === "DOCUMENT" && canReadDocs ? (
                <Link className="link row" href={"/documents/" + job.entityId}>
                  {job.entityType} · {job.entityId.slice(0, 8)}…
                  <ArrowUpRight size={14} />
                </Link>
              ) : (
                <span className="ops-mono">
                  {job.entityType} · {job.entityId.slice(0, 8)}…
                </span>
              ),
          ],
          [t("State", "Trạng thái"), (job) => <Status value={job.state} />],
          [
            t("Attempts & fence", "Lần thử & fence"),
            (job) => (
              <>
                <strong>
                  {job.attemptCount} / {job.maxAttempts}
                </strong>
                <div className="small muted">
                  {t("Fence", "Fence")} #{job.fenceToken}
                </div>
              </>
            ),
          ],
          [
            t("Lease", "Phiên giữ"),
            (job) =>
              job.leaseOwner ? (
                <>
                  <div className="ops-mono">{job.leaseOwner}</div>
                  <div className="small muted">{job.leaseUntil ? date(job.leaseUntil) : "—"}</div>
                </>
              ) : (
                "—"
              ),
          ],
          [
            t("Last error", "Lỗi gần nhất"),
            (job) =>
              job.lastErrorCode ? (
                <>
                  <strong>{job.lastErrorCode}</strong>
                  {job.lastErrorMessage && <div className="small muted">{job.lastErrorMessage}</div>}
                </>
              ) : (
                "—"
              ),
          ],
          [t("Updated", "Cập nhật"), (job) => date(job.updatedAt)],
        ]}
        empty={
          <Empty
            title={
              hasFilter
                ? t("No jobs match these filters", "Không có tác vụ nào khớp bộ lọc")
                : t("No processing jobs yet", "Chưa có tác vụ xử lý nào")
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
  )
}

function JobDetailView({ id }: { id: string }) {
  const { t, w, date } = useApp()
  const query = useResource<JobDetail>("jobs/" + id, {}, true, (state) => {
    const job = state.state.data?.data.job
    return job && isJobActive(job.state) ? 3000 : false
  })
  const detail = query.data?.data
  const job = detail?.job
  const canRetryPerm = !!w.permissions?.includes("job.retry")
  const canReadDocs = !!(w.permissions?.includes("document.read") || w.permissions?.includes("document.upload"))
  const retryable =
    canRetryPerm && job?.state === "DEAD_LETTER"
  const cancellable =
    canRetryPerm && !!job && ["PENDING", "RUNNING", "RETRY_WAIT"].includes(job.state)

  return (
    <>
      <Back href="/operations/jobs">{t("Processing jobs", "Tác vụ xử lý")}</Back>
      <Results query={query}>
        {detail && job && (
          <>
            <PageHeader
              title={job.stage}
              subtitle={
                <span>
                  {job.id} · {job.queue} · v{job.version} <Status value={job.state} />
                </span>
              }
            >
              {w.permissions?.includes("job.inspect") && (
                <Button variant="outline" size="sm" asChild>
                  <Link data-testid="trace-link" href={"/operations/jobs?job=" + id}>
                    {t("View AI trace", "Xem dấu vết AI")}
                  </Link>
                </Button>
              )}
              {cancellable && (
                <Confirm
                  label={t("Cancel job", "Hủy tác vụ")}
                  target={job.stage + " · " + job.id.slice(0, 8)}
                  path={"jobs/" + job.id + "/cancel"}
                  version={job.version}
                  description={t(
                    "Mark this job cancelled and advance its fence token so active workers cannot commit.",
                    "Đánh dấu hủy tác vụ và tăng mã fence để worker đang chạy không thể ghi kết quả.",
                  )}
                  danger
                  reason
                />
              )}
              {retryable && (
                <Confirm
                  label={t("Retry job", "Thử lại tác vụ")}
                  target={job.stage + " · " + job.id.slice(0, 8)}
                  path={"jobs/" + job.id + "/retry"}
                  version={job.version}
                  description={t(
                    "Schedule a fresh generation with reset attempt budget on the durable job ledger.",
                    "Tạo thế hệ mới với ngân sách lần thử mới trên sổ cái tác vụ.",
                  )}
                  reason
                />
              )}
            </PageHeader>

            {(job.lastErrorCode || job.lastErrorMessage) && (
              <div role="alert" className="notice danger row">
                <AlertTriangle size={18} aria-hidden="true" />
                <div>
                  <strong>{job.lastErrorCode ?? t("Job error", "Lỗi tác vụ")}</strong>
                  <div>
                    {job.lastErrorCode && reason(job.lastErrorCode, t)
                      ? reason(job.lastErrorCode, t) + (job.lastErrorMessage ? " · " + job.lastErrorMessage : "")
                      : (job.lastErrorMessage ?? "")}
                  </div>
                </div>
              </div>
            )}

            <section className="panel stack">
              <div className="between">
                <h2>{t("Lease & fencing state", "Trạng thái lease & fence")}</h2>
                <div className="row">
                  <Badge tone="info">
                    {t("Generation", "Thế hệ")} #{job.generation}
                  </Badge>
                  <Badge>
                    {t("Fence", "Fence")} #{job.fenceToken}
                  </Badge>
                </div>
              </div>
              <dl className="master-details">
                <div>
                  <dt>{t("Attempts", "Số lần thử")}</dt>
                  <dd>
                    {job.attemptCount} / {job.maxAttempts}
                  </dd>
                </div>
                <div>
                  <dt>{t("Lease owner", "Worker giữ lease")}</dt>
                  <dd className="ops-mono">{job.leaseOwner || "—"}</dd>
                </div>
                <div>
                  <dt>{t("Lease until", "Lease hết hạn lúc")}</dt>
                  <dd>{job.leaseUntil ? date(job.leaseUntil) : "—"}</dd>
                </div>
                <div>
                  <dt>{t("Due at", "Thời điểm đến hạn")}</dt>
                  <dd>{date(job.dueAt)}</dd>
                </div>
                <div>
                  <dt>{t("Last dispatched", "Gửi gần nhất")}</dt>
                  <dd>{job.lastDispatchedAt ? date(job.lastDispatchedAt) : "—"}</dd>
                </div>
                <div>
                  <dt>{t("Entity", "Thực thể")}</dt>
                  <dd>
                    {job.entityType === "DOCUMENT" && canReadDocs ? (
                      <Link className="link" href={"/documents/" + job.entityId}>
                        {job.entityType} · {job.entityId}
                      </Link>
                    ) : (
                      <span className="ops-mono">
                        {job.entityType} · {job.entityId}
                      </span>
                    )}
                  </dd>
                </div>
                <div>
                  <dt>{t("Run & chunk", "Lần chạy & phân đoạn")}</dt>
                  <dd className="ops-mono">
                    {job.runId} · {job.chunkId}
                  </dd>
                </div>
                <div>
                  <dt>{t("Trace ID", "Mã truy vết")}</dt>
                  <dd className="ops-mono">{job.traceId}</dd>
                </div>
                <div>
                  <dt>{t("Input hash", "Mã băm đầu vào")}</dt>
                  <dd className="ops-mono">{job.inputHash}</dd>
                </div>
              </dl>
            </section>

            <section className="panel stack">
              <h2>{t("Attempt history", "Lịch sử các lần thử")}</h2>
              <Grid
                name={t("Job attempts", "Các lần thử tác vụ")}
                rows={detail.attempts}
                identify={(attempt) => attempt.id}
                columns={[
                  [t("Attempt", "Lần thử"), (attempt) => "#" + attempt.attemptNo],
                  [t("Fence token", "Mã fence"), (attempt) => "#" + attempt.fenceToken],
                  [t("Worker", "Worker"), (attempt) => <span className="ops-mono">{attempt.workerId}</span>],
                  [t("Outcome", "Kết quả"), (attempt) => <Status value={attempt.outcome} />],
                  [
                    t("Error", "Lỗi"),
                    (attempt) =>
                      attempt.errorCode ? (
                        <>
                          <strong>{attempt.errorCode}</strong>
                          {attempt.errorMessage && <div className="small muted">{attempt.errorMessage}</div>}
                        </>
                      ) : (
                        "—"
                      ),
                  ],
                  [t("Started", "Bắt đầu"), (attempt) => date(attempt.startedAt)],
                  [t("Finished", "Kết thúc"), (attempt) => (attempt.finishedAt ? date(attempt.finishedAt) : "—")],
                ]}
                empty={<Empty title={t("No worker attempts recorded yet", "Chưa ghi nhận lần chạy worker nào")} />}
              />
            </section>
          </>
        )}
      </Results>
    </>
  )
}
