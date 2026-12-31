"use client"

import { useState } from "react"
import Link from "next/link"
import { ArrowUpRight, RefreshCw, Search } from "lucide-react"
import { useApp, type Translate } from "@/lib/app"
import type { AiTrace, TraceAttempt, TraceJob, TraceRow } from "@/lib/core.generated"
import { traceLookup } from "@/lib/trace-lookup"
import { Badge, Button, Status } from "@/components/ui"
import { Feedback, Problem, useResource } from "@/components/catalog/api"
import { reason } from "@/components/catalog/reasons"

const stages: Record<string, [string, string]> = {
  DOCUMENT_SCAN: ["File scan", "Quét tệp"],
  DOCUMENT_EXTRACT: ["Document extraction", "Trích xuất chứng từ"],
  MATCH_ROWS: ["Row matching", "Đối khớp dòng"],
  EXTRACTION: ["Extraction", "Trích xuất"],
  EMBEDDING: ["Embedding", "Tạo véc-tơ"],
  RETRIEVAL: ["Retrieval", "Truy xuất"],
  RERANKING: ["Reranking", "Xếp hạng lại"],
  MATCHING: ["Matching", "Đối khớp"],
}
function stageName(stage: string, t: Translate) {
  const label = stages[stage]
  return label ? t(...label) : stage
}
function duration(ms: number | null) {
  return ms === null ? "—" : ms + " ms"
}
function percent(bps: number | null) {
  return bps === null ? "—" : bps / 100 + "%"
}
function cost(micro: number) {
  return "$" + (micro / 1_000_000).toFixed(6)
}

export function TracePanel({ initialJob }: { initialJob: string | null }) {
  const { t } = useApp()
  const [kind, setKind] = useState(initialJob ? "job" : "document")
  const [id, setId] = useState(initialJob ?? "")
  const [lookup, setLookup] = useState(initialJob ? { kind: "job", id: initialJob } : null)
  const [invalid, setInvalid] = useState(false)
  const query = useResource<AiTrace>("ai/trace", lookup ?? {}, !!lookup, (state) =>
    state.state.data?.data.jobs.some((job) => ["RUNNING", "PENDING", "RETRY_WAIT"].includes(job.state)) ? 5000 : false,
  )
  const trace = query.data?.data
  const error = query.error instanceof Problem ? query.error.message : null
  return (
    <section className="panel stack ops-trace" aria-label={t("AI trace", "Dấu vết AI")}>
      <form
        className="ops-trace-search"
        onSubmit={(event) => {
          event.preventDefault()
          const result = traceLookup.safeParse({ kind, id: id.trim() })
          setInvalid(!result.success)
          if (!result.success) return setLookup(null)
          if (lookup?.kind === kind && lookup.id === result.data.id) void query.refetch()
          else setLookup(result.data)
        }}
      >
        <label className="field">
          {t("Trace by", "Truy vết theo")}
          <select data-testid="trace-kind" value={kind} onChange={(e) => {
            setKind(e.target.value)
            setInvalid(false)
          }}>
            <option value="document">{t("Document", "Chứng từ")}</option>
            <option value="job">{t("Job", "Tác vụ")}</option>
            <option value="request">{t("Request", "Yêu cầu")}</option>
          </select>
        </label>
        <label className="field">
          {kind === "document" ? t("Document ID", "Mã chứng từ") :
            kind === "job" ? t("Job ID", "Mã tác vụ") : t("Request ID", "Mã yêu cầu")}
          <input
            data-testid="trace-id"
            autoComplete="off"
            spellCheck={false}
            required
            aria-invalid={invalid}
            value={id}
            placeholder={kind === "request" ? t("Enter a request ID", "Nhập mã yêu cầu") : t("Paste a UUID", "Dán mã UUID")}
            onChange={(event) => {
              setId(event.target.value)
              setInvalid(false)
            }}
          />
        </label>
        <Button data-testid="trace-submit" type="submit"><Search />{t("Find trace", "Truy vết")}</Button>
      </form>
      {invalid && (
        <p className="notice danger" role="alert" data-testid="trace-error">
          {kind === "request" ? t("Use up to 80 letters, digits, dots, dashes or underscores.", "Dùng tối đa 80 chữ cái, chữ số, dấu chấm, gạch ngang hoặc gạch dưới.") :
            t("Enter a complete UUID.", "Nhập đầy đủ mã UUID.")}
        </p>
      )}
      {lookup && (query.error ? (
        <div data-testid="trace-error">
          {error === "AMBIGUOUS_REQUEST" ? (
            <p className="notice warning" role="alert">
              {t("Several records share this request ID. Use a job or document ID.", "Nhiều bản ghi dùng chung mã yêu cầu này. Hãy dùng mã tác vụ hoặc chứng từ.")}
            </p>
          ) : <Feedback error={query.error} retry={() => void query.refetch()} />}
        </div>
      ) : trace ? (
        <div className="stack" data-testid="trace-result" data-entity-id={trace.entityId}>
          <div className="between">
            <div className="row">
              <h2>{t("AI trace", "Dấu vết AI")}</h2>
              {trace.documentStatus && <Status value={trace.documentStatus} />}
              {trace.retrievalDegraded && <Badge tone="warning">{t("Degraded retrieval", "Truy xuất suy giảm")}</Badge>}
            </div>
            <Button data-testid="trace-refresh" size="sm" variant="outline" disabled={query.isFetching} onClick={() => void query.refetch()}>
              <RefreshCw />{t("Refresh", "Làm mới")}
            </Button>
          </div>
          <TraceBody key={lookup.kind + lookup.id} trace={trace} />
        </div>
      ) : <p role="status">{t("Finding trace…", "Đang truy vết…")}</p>)}
    </section>
  )
}

function TraceBody({ trace }: { trace: AiTrace }) {
  const { t, w } = useApp()
  const isDocument = trace.entityType === "DOCUMENT"
  const visible = trace.usageVisible && w.permissions?.includes("audit.read")
  const waits = trace.jobs.flatMap((j) => j.attempts).map((a) => a.queueWaitMs)
  const measured = waits.filter((ms) => ms !== null)
  const usage = trace.usage
  return (
    <>
      <div className="row">
        <span className="small muted">{isDocument ? t("Document", "Chứng từ") : trace.entityType}</span>
        {isDocument && w.permissions?.includes("document.read") ?
          <Link className="link row ops-mono" href={"/documents/" + trace.entityId}>{trace.entityId}<ArrowUpRight size={14} /></Link> :
          <span className="ops-mono">{trace.entityId}</span>}
      </div>
      {trace.documentReasons?.map(code => <div className="notice warning" key={code}>{reason(code, t) ?? code}</div>)}
      <div className="ops-trace-totals">
        <div>
          <span>{t("Queue wait", "Chờ trong hàng đợi")}</span>
          <strong>{measured.length ? duration(measured.reduce((sum, ms) => sum + ms, 0)) : "—"}</strong>
          <span>{measured.length}/{waits.length} {t("shown attempts timed", "lần thử hiển thị có số liệu")}</span>
        </div>
        {isDocument && (
          <div>
            <span>{t("Extraction confidence", "Độ tin cậy trích xuất")}</span>
            <strong>{percent(trace.confidenceBps)}</strong>
            <span>{trace.rowCount ?? "—"} {t("rows", "dòng")}</span>
          </div>
        )}
        {visible && (
          <>
            <div data-testid="trace-usage">
              <span>{t("Input / output tokens", "Token vào / ra")}</span>
              <strong>{usage.inputTokens} / {usage.outputTokens}</strong>
              <span>{usage.calls} {t("provider calls", "lượt gọi mô hình")}</span>
            </div>
            <div>
              <span>{t("Est. cost (USD)", "Chi phí ước tính (USD)")}</span>
              <strong>{cost(usage.estimatedCostMicroUsd)}</strong>
              <span>{usage.fallbackCalls} {t("fallbacks", "dự phòng")} · {usage.repairCalls} {t("repairs", "sửa lỗi")}</span>
            </div>
            <div>
              <span>{t("Recorded cache rate", "Tỷ lệ dùng bộ nhớ đệm")}</span>
              <strong>{percent(usage.cacheRateBps)}</strong>
              <span>{usage.cacheTokens}/{usage.inputTokens} {t("input tokens", "token đầu vào")}</span>
            </div>
          </>
        )}
      </div>
      <div>
        <h3>{t("Processing timeline", "Tiến trình xử lý")}</h3>
        <p className="small muted">{t("Stage times include nested calls and can overlap. A dash means no measurement.", "Thời gian từng bước có thể trùng nhau do bao gồm bước con. Dấu gạch ngang là chưa có số liệu.")}</p>
      </div>
      {trace.jobs.length === 0 && <p>{t("No jobs recorded yet.", "Chưa ghi nhận tác vụ.")}</p>}
      <ol className="ops-timeline">
        {trace.jobs.map((job) => <JobHistory key={job.id} job={job} currentRunId={trace.currentRunId} />)}
      </ol>
      {trace.jobsTruncated && <Truncated />}
      <details className="ops-disclosure">
        <summary>{t("Redacted inputs and request IDs", "Đầu vào đã ẩn dữ liệu nhạy cảm và mã yêu cầu")}</summary>
        {isDocument && (
          <div className="ops-trace-item">
            <span>{trace.documentType ?? "—"} · {trace.inputBytes ?? "—"} bytes · {trace.pageCount ?? "—"} {t("pages", "trang")}</span>
            <span>{t("Parser", "Bộ phân tích")} · {trace.extractionMethod ?? "—"} · {trace.parserVersion ?? "—"}</span>
            <span>{t("Model", "Mô hình")} · {trace.modelVersion ?? "—"}</span>
            <span>{t("Current run", "Lần chạy hiện tại")} · {trace.currentRunId ?? "—"}</span>
          </div>
        )}
        <div className="ops-trace-item ops-mono" data-testid="trace-request-ids">
          {trace.requestIds.length ? trace.requestIds.map((id) => <span key={id}>{id}</span>) : "—"}
          {trace.requestsTruncated && <Truncated />}
        </div>
      </details>
      {visible && (
        <details className="ops-disclosure">
          <summary>{t("Provider calls", "Lượt gọi mô hình")} · {usage.calls}</summary>
          {trace.providerCalls.length === 0 && <p>{t("No recorded calls", "Chưa ghi nhận lượt gọi")}</p>}
          {trace.providerCalls.map((call, i) => (
            <div key={i} className="ops-trace-item">
              <div className="row">
                <strong>{call.provider} · {call.model}</strong>
                <Status value={call.status} />
                {call.fallbackUsed && <Badge tone="warning">{t("Fallback", "Dự phòng")}</Badge>}
                {call.repairUsed && <Badge tone="warning">{t("Repair", "Sửa lỗi")}</Badge>}
                {call.errorClass}
              </div>
              <span>{t("Call attempt", "Lần gọi")} #{call.attemptNo} · {duration(call.latencyMs)} · {call.inputTokens} / {call.outputTokens} {t("tokens in / out", "token vào / ra")} · {call.cacheTokens} {t("cached", "từ bộ nhớ đệm")} · {cost(call.estimatedCostMicroUsd)} {t("estimated", "ước tính")}</span>
              {call.jobId && <Link className="link ops-mono" href={"/operations/jobs/" + call.jobId}>{call.jobId}</Link>}
            </div>
          ))}
          {trace.callsTruncated && <Truncated />}
        </details>
      )}
      {isDocument && (
        <section className="stack">
          <h3>{t("Current output and match evidence", "Kết quả hiện tại và bằng chứng đối khớp")}</h3>
          {trace.rows.length === 0 && <p>{t("No extracted rows yet.", "Chưa có dòng trích xuất.")}</p>}
          {trace.rows.map((row) => <RowEvidence row={row} key={row.ordinal} />)}
          {trace.rowsTruncated && <Truncated />}
        </section>
      )}
    </>
  )
}

function Truncated() {
  const { t } = useApp()
  return <p className="small muted">{t("Only a subset is shown.", "Chỉ hiển thị một phần kết quả.")}</p>
}

function JobHistory({ job, currentRunId }: { job: TraceJob; currentRunId: string | null }) {
  const { t, w, date } = useApp()
  const previous = currentRunId && ["MATCH_ROWS", "DOCUMENT_EXTRACT"].includes(job.stage) && job.runId !== currentRunId
  const retry = job.state === "DEAD_LETTER" && w.permissions?.includes("job.retry") && !previous
  return (
    <li data-testid="trace-job" data-job-id={job.id}>
      <div className="between">
        <div className="row">
          <strong>{stageName(job.stage, t)}</strong>
          <Status value={job.state} />
          {previous && <Badge>{t("Other run", "Lần chạy khác")}</Badge>}
          <span className="small muted">{date(job.createdAt)}</span>
        </div>
        <Link className="row link" href={"/operations/jobs/" + job.id}>
          {retry ? t("Review retry", "Xem xét thử lại") : t("Job details", "Chi tiết tác vụ")}
          <ArrowUpRight size={14} />
        </Link>
      </div>
      {job.attempts.length ? job.attempts.map((a) => <Attempt attempt={a} key={a.attemptNo} />) :
        <p className="small muted">{t("No recorded attempts", "Chưa ghi nhận lần thử")}</p>}
      {job.attemptsTruncated && <Truncated />}
      <details className="small">
        <summary>{t("Job and trace IDs", "Mã tác vụ và mã truy vết")}</summary>
        <div className="ops-trace-item ops-mono">
          <span>{t("Job", "Tác vụ")} · {job.id} · {t("Generation", "Thế hệ")} {job.generation}</span>
          <span>{t("Run", "Lần chạy")} · {job.runId}</span>
          <span>{t("Trace", "Truy vết")} · {job.traceId ?? "—"}</span>
        </div>
      </details>
    </li>
  )
}

function Attempt({ attempt }: { attempt: TraceAttempt }) {
  const { t, date } = useApp()
  return (
    <div className="ops-trace-item">
      <div className="row">
        <strong>#{attempt.attemptNo}</strong>
        {attempt.generation !== null && <span>{t("Gen", "Thế hệ")} {attempt.generation}</span>}
        <Status value={attempt.outcome} />
        <span>{t("Queue", "Chờ")} · {duration(attempt.queueWaitMs)}</span>
        <span>{t("Duration", "Thời gian")} · {duration(attempt.durationMs)}</span>
        <span className="small muted">{date(attempt.startedAt)} → {attempt.finishedAt ? date(attempt.finishedAt) : "—"}</span>
      </div>
      {(attempt.errorClass || attempt.errorCode) && (
        <div className="row">
          {attempt.errorClass && <Badge tone="warning">{attempt.errorClass}</Badge>}
          {attempt.errorCode && <span>{reason(attempt.errorCode, t) ?? attempt.errorCode}</span>}
        </div>
      )}
      {attempt.observations.map((s) => (
        <div className="ops-trace-stage" key={s.stage} data-testid="trace-stage" data-stage={s.stage} data-status={s.status}>
          <span>{stageName(s.stage, t)}</span>
          {s.status === "SKIPPED" ? <Badge>{t("Skipped", "Bỏ qua")}</Badge> : <Status value={s.status} />}
          <span>{s.status === "SKIPPED" ? "—" : duration(s.durationMs)}</span>
          <span className="small muted">{s.calls} {t("calls", "lượt")}</span>
        </div>
      ))}
    </div>
  )
}

function RowEvidence({ row }: { row: TraceRow }) {
  const { t } = useApp()
  return (
    <details className="ops-disclosure" data-testid="trace-row" data-ordinal={row.ordinal}>
      <summary>
        {t("Row", "Dòng")} {row.ordinal} · {row.decision ? <Status value={row.decision} /> : t("Awaiting decision", "Chờ quyết định")}
        <span className="small muted"> · {row.evidenceCount} {t("source references", "tham chiếu nguồn")}</span>
      </summary>
      <div className="ops-trace-item">
        <span>{t("Extraction confidence", "Độ tin cậy trích xuất")} · {percent(row.confidenceBps)}</span>
        <span>{row.candidateCount} {t("candidates", "ứng viên")} · {t("Top score", "Điểm cao nhất")} {percent(row.topScoreBps)} {row.exact && t("· Exact identifier", "· Mã định danh chính xác")}</span>
        {row.failedGates.length > 0 && <strong>{t("Blocking gates", "Cổng chặn")} · {row.failedGates.join(", ")}</strong>}
        {row.reasons.map((code) => <span key={code}>{reason(code, t) ?? code}</span>)}
      </div>
    </details>
  )
}
