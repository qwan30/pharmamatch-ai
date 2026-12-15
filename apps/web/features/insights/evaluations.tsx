import { useState } from "react"
import { CircleAlert, Play } from "lucide-react"
import { useApp } from "@/lib/app"
import { DeltaPill, StageProgressBar } from "@/components/charts"
import { Badge, Button, Empty, PageHeader, Tabs } from "@/components/ui"
import { summarize, type Evaluation, type EvaluationCase } from "./evaluation"
import { PagedTable } from "./reports-panel"
import "@/components/charts/charts.css"

const percent = (v: number | null) => (v === null ? "—" : (100 * v).toFixed(2) + "%")
const delta = (a: number | null, b: number | null, scale = 1) => {
  if (a === null || b === null) return "—"
  return (b > a ? "+" : "") + ((b - a) * scale).toFixed(scale === 1 ? 0 : 2)
}

function Comparison({ run }: { run: Evaluation }) {
  const { t, locale } = useApp()
  const [slice, setSlice] = useState("all")
  const cases = run.cases.filter((c) => slice === "all" || c.slice === slice)
  const labels: Record<EvaluationCase["slice"], string> = {
    exact: t("Exact", "Chính xác"),
    noise: t("Formatting", "Định dạng"),
    conflict: t("Conflicts", "Xung đột"),
    missing: t("Missing evidence", "Thiếu bằng chứng"),
  }
  const baseline = t("Code only", "Chỉ dựa vào mã"),
    variant = t("Code + identity checks", "Mã và kiểm tra định danh")
  const slices = [...new Set(run.cases.map((c) => c.slice))].map((key) => ({
    label: labels[key],
    value: key,
    count: run.cases.filter((c) => c.slice === key).length,
  }))
  const a = summarize(cases, "baseline"),
    b = summarize(cases, "candidate")

  const metrics: {
    name: string
    left: string | number
    right: string | number
    diff: number | null
    diffText: string
    direction: "higher-is-better" | "lower-is-better" | "neutral"
  }[] = [
    {
      name: t("Automatic decisions", "Quyết định tự động"),
      left: a.accepted + " / " + a.n,
      right: b.accepted + " / " + b.n,
      diff: b.accepted - a.accepted,
      diffText: delta(a.accepted, b.accepted),
      direction: "neutral",
    },
    {
      name: t("Unsafe acceptances", "Chấp nhận không an toàn"),
      left: a.unsafe,
      right: b.unsafe,
      diff: b.unsafe - a.unsafe,
      diffText: delta(a.unsafe, b.unsafe),
      direction: "lower-is-better",
    },
    {
      name: t("Precision", "Độ chính xác"),
      left: percent(a.precision),
      right: percent(b.precision),
      diff: a.precision !== null && b.precision !== null ? b.precision - a.precision : null,
      diffText: delta(a.precision, b.precision, 100),
      direction: "higher-is-better",
    },
    {
      name: t("One-sided 95% lower bound", "Cận dưới một phía 95%"),
      left: percent(a.lower),
      right: percent(b.lower),
      diff: a.lower !== null && b.lower !== null ? b.lower - a.lower : null,
      diffText: delta(a.lower, b.lower, 100),
      direction: "higher-is-better",
    },
    {
      name: t("Eligible coverage", "Độ phủ đủ điều kiện"),
      left: percent(a.coverage),
      right: percent(b.coverage),
      diff: a.coverage !== null && b.coverage !== null ? b.coverage - a.coverage : null,
      diffText: delta(a.coverage, b.coverage, 100),
      direction: "higher-is-better",
    },
  ]

  const rateCards: {
    key: string
    title: string
    base: number | null
    cand: number | null
  }[] = [
    { key: "precision", title: t("Precision", "Độ chính xác"), base: a.precision, cand: b.precision },
    { key: "lower", title: t("One-sided 95% lower bound", "Cận dưới một phía 95%"), base: a.lower, cand: b.lower },
    { key: "coverage", title: t("Eligible coverage", "Độ phủ đủ điều kiện"), base: a.coverage, cand: b.coverage },
  ]

  const abstain = t("Review", "Xem xét")
  return (
    <>
      <section className="panel stack">
        <div className="between">
          <h2>{t("Offline comparison", "So sánh ngoại tuyến")}</h2>
          <span className="muted small">
            {run.id} · {new Date(run.at).toLocaleString(locale === "vi" ? "vi-VN" : "en-GB")}
          </span>
        </div>
        <Tabs
          items={[{ label: t("All cases", "Tất cả"), value: "all", count: run.cases.length }, ...slices]}
          value={slice}
          onChange={setSlice}
        />
        <div className="ins-eval-grid">
          <div className="ins-eval-card">
            <div className="between">
              <span className="small muted">{t("Unsafe acceptances", "Chấp nhận không an toàn")}</span>
              <DeltaPill
                value={b.unsafe - a.unsafe}
                text={delta(a.unsafe, b.unsafe)}
                direction="lower-is-better"
              />
            </div>
            <strong className="numeric ins-eval-safety">
              {a.unsafe} → {b.unsafe}
            </strong>
            <span className="small muted">
              {baseline} → {variant}
            </span>
          </div>
          {rateCards.map((card) => {
            const diff = card.base !== null && card.cand !== null ? card.cand - card.base : null
            return (
              <div className="ins-eval-card" key={card.key}>
                <div className="between">
                  <span className="small muted">{card.title}</span>
                  <DeltaPill
                    value={diff}
                    text={delta(card.base, card.cand, 100)}
                    direction="higher-is-better"
                  />
                </div>
                <StageProgressBar
                  label={baseline}
                  valueText={percent(card.base)}
                  percent={card.base === null ? null : card.base * 100}
                  tone="lavender"
                />
                <StageProgressBar
                  label={variant}
                  valueText={percent(card.cand)}
                  percent={card.cand === null ? null : card.cand * 100}
                  tone="olive"
                />
              </div>
            )
          })}
        </div>
        <div className="table-wrap" role="region" tabIndex={0} aria-label={t("Metric comparison", "So sánh chỉ số")}>
          <table>
            <thead>
              <tr>
                {[t("Metric", "Chỉ số"), baseline, variant, t("Change", "Thay đổi")].map((h) => (
                  <th key={h} scope="col">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {metrics.map((m) => (
                <tr key={m.name}>
                  <td>{m.name}</td>
                  <td className="numeric">{m.left}</td>
                  <td className="numeric">{m.right}</td>
                  <td className="numeric">
                    <DeltaPill value={m.diff} text={m.diffText} direction={m.direction} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="small muted">
          {t(
            "Changes for rates are percentage points. Precision uses automatic decisions. Coverage uses eligible rows. The confidence bound is exact Clopper–Pearson. A dash indicates no denominator.",
            "Thay đổi tỷ lệ tính bằng điểm phần trăm. Độ chính xác dựa trên quyết định tự động. Độ phủ tính trên dòng đủ điều kiện. Cận tin cậy dùng Clopper–Pearson chính xác. Dấu gạch ngang biểu thị thiếu mẫu số.",
          )}
        </p>
      </section>
      <section className="panel stack">
        <h2>{t("Case evidence", "Bằng chứng theo trường hợp")}</h2>
        <PagedTable
          rows={cases}
          caption={t("Case outcomes", "Kết quả từng trường hợp")}
          headers={[t("Input", "Đầu vào"), t("Expected", "Kỳ vọng"), baseline, variant, t("Reason", "Lý do")]}
          render={(r) => (
            <tr key={run.cases.indexOf(r)}>
              <td>
                <strong>{r.code || "—"}</strong>
                <div className="small muted">{r.evidence}</div>
                <div className="small">{labels[r.slice]}</div>
              </td>
              <td>{r.expected ?? abstain}</td>
              {(["baseline", "candidate"] as const).map((key) => (
                <td key={key}>
                  <Badge tone={r[key] === r.expected ? "success" : "danger"}>{r[key] ?? abstain}</Badge>
                </td>
              ))}
              <td>{r.reason}</td>
            </tr>
          )}
        />
        <details>
          <summary>{t("Run details and SHA-256 fingerprints", "Chi tiết lần chạy và mã SHA-256")}</summary>
          <dl className="ins-attrs">
            <div>
              <dt>{t("Dataset", "Tập dữ liệu")}</dt>
              <dd>{run.dataset}</dd>
            </div>
            <div>
              <dt>{t("Matching functions", "Hàm đối sánh")}</dt>
              <dd>{run.code}</dd>
            </div>
            <div>
              <dt>{t("Provider", "Nhà cung cấp")}</dt>
              <dd>{t("Local rules · no external model", "Quy tắc cục bộ · không dùng mô hình ngoài")}</dd>
            </div>
          </dl>
        </details>
      </section>
    </>
  )
}
export function Evaluations() {
  const { w, t, can, act, pending } = useApp()
  const [id, select] = useState("")
  const runs = w.evaluations ?? []
  const current = runs.find((r) => r.id === id) ?? runs[0]
  const run = async () => {
    const result = await act("insights.evaluate", {})
    if (result?.id) select(result.id)
  }
  return (
    <>
      <PageHeader
        title={t("Matching evaluations", "Đánh giá đối sánh")}
        subtitle={t(
          "A repeatable check on a small, fixed synthetic sample.",
          "Kiểm tra lặp lại trên mẫu dữ liệu nhỏ, cố định và mô phỏng.",
        )}
      >
        {!!current && (
          <select
            aria-label={t("Evaluation run", "Lần đánh giá")}
            value={current.id}
            onChange={(e) => select(e.target.value)}
          >
            {runs.map((r) => (
              <option key={r.id}>{r.id}</option>
            ))}
          </select>
        )}
        {can("Admin") && (
          <Button onClick={run} disabled={pending}>
            <Play />
            {t("Run evaluation", "Chạy đánh giá")}
          </Button>
        )}
      </PageHeader>
      <div className="notice danger">
        <div className="row">
          <CircleAlert size={17} />
          <strong>{t("Calibrated automation disabled", "Đã tắt tự động hóa theo hiệu chuẩn")}</strong>
        </div>
        <p>
          {t(
            "This smoke test cannot validate the 99.5% lower precision bound on independent held-out data. Verified exact codes still use identity checks.",
            "Bộ kiểm tra nhỏ này chưa đủ để xác nhận cận dưới độ chính xác 99,5% trên dữ liệu kiểm thử độc lập. Mã chính xác đã xác minh vẫn qua kiểm tra định danh.",
          )}
        </p>
        <code>CALIBRATED_AUTO_ENABLED=false</code>
      </div>
      {current ? (
        <Comparison run={current} key={current.id} />
      ) : (
        <Empty
          title={t("No evaluation runs yet", "Chưa có lần đánh giá nào")}
          description={t(
            "Run the fixed sample check to inspect exact-match and conflict rules.",
            "Chạy kiểm tra trên mẫu cố định để xem quy tắc khớp chính xác và xung đột.",
          )}
        />
      )}
    </>
  )
}
