import Link from "next/link"
import { useState } from "react"
import { Results, useList, useResource } from "@/components/catalog/api"
import { Back, Grid } from "@/components/catalog/shared"
import { DeltaPill, StageProgressBar } from "@/components/charts"
import { Empty, PageHeader, Status } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { EvalRun } from "@/lib/core.generated"
import { readComparison, variantNames, type Comparison } from "./comparison"
import "../charts/charts.css"

const runsPage = "/operations/evaluations"

export function EvaluationRuns() {
  const { t, date } = useApp()
  const runs = useList<EvalRun>("eval-runs", {}, (query) =>
    query.state.data?.data.some((run) => run.state === "PENDING") ? 15_000 : false,
  )
  return (
    <>
      <PageHeader
        title={t("Evaluations", "Đánh giá")}
        subtitle={t(
          "Inspect offline results for this organization. Select a run to compare matching methods.",
          "Xem kết quả ngoại tuyến của tổ chức này. Chọn một lần chạy để so sánh các phương pháp đối sánh.",
        )}
      />
      <Results query={runs}>
        <Grid
          name={t("Evaluation runs", "Các lần chạy đánh giá")}
          empty={<Empty title={t("No evaluation runs yet", "Chưa có lần chạy đánh giá nào")} />}
          rows={runs.rows}
          identify={(run) => run.id}
          columns={[
            [t("Run", "Lần chạy"), (run) => (
              <Link className="link ops-mono" href={runsPage + "/" + run.id}>{run.id}</Link>
            )],
            [t("Created", "Đã tạo"), (run) => date(run.createdAt)],
            [t("State", "Trạng thái"), (run) => run.state === "PENDING"
              ? t("Awaiting results", "Đang chờ kết quả")
              : run.state === "RECORDED" ? t("Recorded", "Đã ghi nhận") : run.state],
            [t("Dataset", "Bộ dữ liệu"), (run) => <code>{run.datasetSha256.slice(0, 12)}</code>],
            [t("Commit", "Bản mã nguồn"), (run) => <code>{run.commitSha.slice(0, 12)}</code>],
          ]}
        />
        {runs.pager}
      </Results>
    </>
  )
}

export function EvaluationDetail({ id }: { id: string }) {
  const { t } = useApp()
  const query = useResource<EvalRun>("eval-runs/" + id, {}, true, (q) =>
    q.state.data?.data.state === "PENDING" ? 15_000 : false,
  )
  const run = query.data?.data
  return (
    <>
      <Back href={runsPage}>{t("Evaluation runs", "Các lần chạy đánh giá")}</Back>
      <PageHeader title={t("Evaluation results", "Kết quả đánh giá")} />
      <Results query={query}>{run && <RunReport run={run} />}</Results>
    </>
  )
}

function RunReport({ run }: { run: EvalRun }) {
  const { t, date } = useApp()
  const report = run.state === "RECORDED" ? readComparison(run) : undefined
  const metadata = [
    [t("Run", "Lần chạy"), run.id],
    [t("Version", "Phiên bản"), run.version],
    [t("Created", "Đã tạo"), date(run.createdAt)],
    [t("Recorded", "Đã ghi nhận"), run.recordedAt ? date(run.recordedAt) : "—"],
    [t("Commit", "Bản mã nguồn"), run.commitSha],
    [t("Dataset SHA-256", "SHA-256 bộ dữ liệu"), run.datasetSha256],
    [t("Configuration SHA-256", "SHA-256 cấu hình"), run.configSha256],
    [t("Manifest SHA-256", "SHA-256 tệp kết quả"), run.manifestSha256],
  ]
  if (report) {
    metadata.push(
      [t("Runner SHA-256", "SHA-256 trình đánh giá"), report.runner_sha256],
      [t("Runtime SHA-256", "SHA-256 mã thực thi"), report.runtime_sha256],
      [t("Gates SHA-256", "SHA-256 quy tắc kiểm định"), report.gates_sha256],
      [t("Data lock SHA-256", "SHA-256 tệp khóa dữ liệu"), report.data_lock_sha256],
    )
  }
  return (
    <>
      {run.state === "PENDING" ? (
        <p role="status" className="notice">{t("Awaiting results", "Đang chờ kết quả")}</p>
      ) : report ? (
        <ComparisonReport report={report} />
      ) : (
        <p role="alert" className="notice danger">
          {t(
            "The report format is unsupported or its data does not match this run.",
            "Định dạng báo cáo chưa được hỗ trợ hoặc dữ liệu không khớp với lần chạy này.",
          )}
        </p>
      )}
      <section className="panel stack">
        <h2>{t("Run details", "Chi tiết lần chạy")}</h2>
        <dl className="master-details">
          {metadata.map(([label, value]) => (
            <div key={label}><dt>{label}</dt><dd className="ops-mono">{value}</dd></div>
          ))}
        </dl>
      </section>
    </>
  )
}

function ComparisonReport({ report }: { report: Comparison }) {
  const { t, locale } = useApp()
  const [slice, setSlice] = useState("")
  const baseline = report.variants.exact_only
  const rows = variantNames.map((name) => {
    const variant = report.variants[name]
    return { name, ...(slice ? variant.slices[slice] : variant.overall) }
  })
  const delta = new Intl.NumberFormat(locale, { maximumFractionDigits: 6, signDisplay: "exceptZero" })
  const reference = rows[0].top_1
  const paths = Object.entries(report.decision_paths).map(([name, metrics]) => ({ name, ...metrics }))
  const best = rows.reduce<(typeof rows)[number] | null>((top, row) => {
    if (row.top_1 === null) return top
    if (!top || top.top_1 === null || row.top_1 > top.top_1) return row
    return top
  }, null)
  const bestDiff = !best || best.top_1 === null || reference === null ? null : best.top_1 - reference

  return (
    <>
      <section className="panel stack">
        <h2>{t("Development comparison", "So sánh trong môi trường phát triển")}</h2>
        <p className="notice warning row">
          <span>
            {t("Synthetic test data. Ineligible for release.", "Dữ liệu kiểm thử mô phỏng. Không đủ điều kiện phát hành.")}
          </span>
          <Status value={report.candidate_gate} />
          <span className="ops-mono">{report.candidate_gate}</span>
        </p>
        <div className="ops-eval-kpis">
          <div className="ops-eval-kpi">
            <span className="small muted">{t("Best Top 1", "Top 1 cao nhất")}</span>
            <strong className="ops-eval-kpi-val">
              {best && best.top_1 !== null ? (best.top_1 * 100).toFixed(1) + "%" : "—"}
            </strong>
            <div className="row">
              <span className="ops-mono muted">{best ? best.name : "—"}</span>
              <DeltaPill
                value={bestDiff}
                text={bestDiff === null ? "—" : delta.format(bestDiff)}
                direction="higher-is-better"
              />
            </div>
          </div>
          <div className="ops-eval-kpi">
            <span className="small muted">{t("Offline safety checks", "Kiểm tra an toàn ngoại tuyến")}</span>
            <div className="ops-eval-kpi-val">
              <Status value={report.safety_verdict} />
            </div>
            <span className="small muted">{report.model} ({report.model_mode})</span>
          </div>
          <div className="ops-eval-kpi">
            <span className="small muted">{t("Compute time p50 / p95", "Thời gian tính p50 / p95")}</span>
            <strong className="ops-eval-kpi-val">
              {report.compute_latency_ms.p50} / {report.compute_latency_ms.p95} ms
            </strong>
            <span className="small muted">
              {t("Provider calls", "Lượt gọi NCC")}: {report.provider_calls}
            </span>
          </div>
          <div className="ops-eval-kpi">
            <span className="small muted">{t("Release gate", "Cổng phát hành")}</span>
            <div className="ops-eval-kpi-val">
              <Status value={report.candidate_gate} />
            </div>
            <span className="small muted">CALIBRATED_AUTO_ENABLED={String(report.calibrated_auto_enabled)}</span>
          </div>
        </div>
        <dl className="master-details">
          <div><dt>{t("Model", "Mô hình")}</dt><dd className="ops-mono">{report.model} ({report.model_mode})</dd></div>
          <div><dt>{t("Dataset split", "Phân tập dữ liệu")}</dt><dd>{report.split}</dd></div>
          <div><dt>{t("Provider calls", "Lượt gọi nhà cung cấp")}</dt><dd>{report.provider_calls}</dd></div>
          <div><dt>Tokens</dt><dd>{report.tokens}</dd></div>
          <div><dt>{t("Compute time p50 / p95 (ms)", "Thời gian tính p50 / p95 (ms)")}</dt>
            <dd>{report.compute_latency_ms.p50} / {report.compute_latency_ms.p95}</dd>
          </div>
          <div><dt>CALIBRATED_AUTO_ENABLED</dt><dd>{String(report.calibrated_auto_enabled)}</dd></div>
        </dl>
      </section>
      <div className="between">
        <h2>{t("Matching methods", "Phương pháp đối sánh")}</h2>
        <label className="field">
          {t("Data slice", "Nhóm dữ liệu")}
          <select value={slice} onChange={(event) => setSlice(event.target.value)}>
            <option value="">{t("All rows", "Tất cả các dòng")}</option>
            {Object.keys(baseline.slices).sort().map((name) => <option key={name}>{name}</option>)}
          </select>
        </label>
      </div>
      <p role="status" className="small muted">
        {t("Rows with one valid match", "Số dòng có một kết quả đúng")} {rows[0].uniquely_matchable} / {rows[0].rows}.
        {" "}{t("Rates use these rows only. A dash means no estimate.", "Tỷ lệ chỉ tính trên các dòng này. Dấu gạch ngang chỉ giá trị chưa ước tính.")}
      </p>
      <section className="panel stack ops-eval-visual">
        <h3>{t("Visual method comparison", "Biểu đồ so sánh phương pháp")}</h3>
        <div className="ops-eval-list">
          {rows.map((row) => {
            const diff = reference === null || row.top_1 === null ? null : row.top_1 - reference
            return (
              <div className="ops-eval-row" key={row.name}>
                <div className="between">
                  <span className="ops-mono">{row.name}</span>
                  <DeltaPill
                    value={diff}
                    text={diff === null ? "—" : delta.format(diff)}
                    direction="higher-is-better"
                  />
                </div>
                <div className="ops-eval-bars">
                  <StageProgressBar
                    label="Top 1"
                    valueText={row.top_1 === null ? "—" : row.top_1.toFixed(4)}
                    percent={row.top_1 === null ? null : row.top_1 * 100}
                    tone="olive"
                  />
                  <StageProgressBar
                    label={"Recall@" + report.top_k}
                    valueText={row.recall_at_k === null ? "—" : row.recall_at_k.toFixed(4)}
                    percent={row.recall_at_k === null ? null : row.recall_at_k * 100}
                    tone="lavender"
                  />
                </div>
              </div>
            )
          })}
        </div>
      </section>
      <Grid
        name={t("Method comparison", "So sánh phương pháp")}
        rows={rows}
        identify={(row) => row.name}
        columns={[
          [t("Variant", "Biến thể"), (row) => <span className="ops-mono">{row.name}</span>],
          ["Top 1", (row) => row.top_1 ?? "—", "number"],
          [t("Top 1 Δ vs exact_only", "Chênh lệch Top 1 so với exact_only"), (row) => {
            const diff = reference === null || row.top_1 === null ? null : row.top_1 - reference
            return (
              <DeltaPill
                value={diff}
                text={diff === null ? "—" : delta.format(diff)}
                direction="higher-is-better"
              />
            )
          }, "number"],
          ["Recall@" + report.top_k, (row) => row.recall_at_k ?? "—", "number"],
          ["MRR", (row) => row.mrr ?? "—", "number"],
          [t("For review", "Cần duyệt"), (row) => row.review_rows, "number"],
          [t("Retrieved without a unique label", "Truy xuất khi không có nhãn duy nhất"),
            (row) => row.retrieved_without_unique_label, "number"],
        ]}
      />
      <h2>{t("Decision paths across all rows", "Nhánh quyết định trên toàn bộ dữ liệu")}</h2>
      <Grid
        name={t("Precision and lower bounds", "Độ chính xác và cận dưới")}
        rows={paths}
        identify={(path) => path.name}
        columns={[
          [t("Path", "Nhánh"), (path) => <span className="ops-mono">{path.name}</span>],
          [t("Decisions", "Quyết định"), (path) => path.decisions, "number"],
          [t("Errors", "Lỗi"), (path) => path.errors ?? "—", "number"],
          [t("Missed exact", "Bỏ sót khớp chính xác"), (path) => path.missed_exact ?? "—", "number"],
          [t("Precision", "Độ chính xác"), (path) => path.precision ?? "—", "number"],
          [t("Independent groups", "Nhóm độc lập"), (path) => path.independent_components ?? "—", "number"],
          [t("Group failures", "Nhóm có lỗi"), (path) => path.component_failures ?? "—", "number"],
          [t("Clopper–Pearson 95% lower bound", "Cận dưới Clopper–Pearson 95%"), (path) => path.cp95_lower ?? "—", "number"],
          [t("Group bootstrap lower bound", "Cận dưới bootstrap theo nhóm"), (path) => path.group_bootstrap_lower ?? "—", "number"],
        ]}
      />
    </>
  )
}
