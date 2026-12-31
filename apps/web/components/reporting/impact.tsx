"use client"

import { useState } from "react"
import { Results, useResource, useSave } from "@/components/catalog/api"
import { Button } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { ImpactObservation, ImpactReport, ImpactArm, ImpactReceipt } from "@/lib/core.generated"

const path = "reports/impact"

function useLabels() {
  const { t, locale } = useApp()
  const format = new Intl.NumberFormat(locale === "vi" ? "vi-VN" : "en", { maximumFractionDigits: 2 })
  const mean = (sum: number, n: number) => (n ? format.format(sum / n) : "—")
  const cost = (sum: number, n: number) => (n ? format.format(Math.round(sum / n)) : "—")
  const rate = (count: number, total: number) =>
    total ? `${mean(count * 100, total)}% (${count}/${total})` : "— (0/0)"
  const arms: Record<string, string> = {
    MANUAL: t("Manual", "Thủ công"),
    TRADITIONAL: t("Traditional automation", "Tự động hóa truyền thống"),
    AI_ASSISTED: t("AI-assisted", "Có AI hỗ trợ"),
  }
  const fields = {
    reviewSeconds: t("Review (s)", "Duyệt (giây)"),
    procurementSeconds: t("Procurement work (s)", "Xử lý mua hàng (giây)"),
    checkingSeconds: t("Checking (s)", "Kiểm tra (giây)"),
    correctionSeconds: t("Correction (s)", "Sửa lỗi (giây)"),
    aiWaitSeconds: t("AI wait (s)", "Chờ AI (giây)"),
    elapsedSeconds: t("Start to finish (s)", "Từ đầu đến cuối (giây)"),
    rows: t("Input rows", "Dòng đầu vào"),
    autoMatched: t("Auto-matched rows", "Dòng khớp tự động"),
    reviewed: t("Human-reviewed rows", "Dòng đã duyệt thủ công"),
    knownDiscrepancies: t("Labeled discrepant rows", "Dòng có sai lệch theo nhãn"),
    detected: t("Correctly flagged rows", "Dòng phát hiện đúng"),
    falsePositives: t("False alarms", "Cảnh báo sai"),
    rework: t("Rows reworked", "Dòng làm lại"),
    hourlyVnd: t("Labor rate (VND/h)", "Đơn giá công (VND/giờ)"),
    aiVnd: t("AI cost (VND)", "Chi phí AI (VND)"),
    readySeconds: t("Time to ready (s)", "Đến khi sẵn sàng (giây)"),
    leadSeconds: t("Purchase lead (s)", "Chờ nhận hàng (giây)"),
  }
  return { t, mean, cost, rate, fields, arms }
}

function Capture() {
  const { t, fields, arms } = useLabels()
  const { save, pending, feedback, failedStatus } = useSave()
  const [saved, setSaved] = useState("")
  return (
    <details className="panel stack">
      <summary>{t("Record a synthetic observation", "Ghi nhận một lần đo giả lập")}</summary>
      <p>
        {t(
          "Use one case ID, row count and reference labels across methods. Enter non-overlapping active work. Count concurrent waits once in elapsed time. Leave unknown readiness and lead blank. Enter zero only when measured or inapplicable.",
          "Dùng chung mã, số dòng và nhãn chuẩn cho ba phương pháp. Nhập thời gian thao tác không chồng lấn. Thời gian toàn trình chỉ tính một lần các khoảng chờ đồng thời. Để trống hai mốc sẵn sàng và nhận hàng nếu chưa biết. Chỉ nhập 0 khi đã đo hoặc không áp dụng.",
        )}
      </p>
      <form
        className="stack"
        onChange={(event) => {
          setSaved("")
          const box = event.currentTarget.elements.namedItem("confirmed")
          if (box instanceof HTMLInputElement && event.nativeEvent.target !== box) box.checked = false
        }}
        onSubmit={async (event) => {
          event.preventDefault()
          const form = event.currentTarget
          const values = new FormData(form)
          const metrics = Object.fromEntries(
            Object.keys(fields)
              .filter((k) => values.get(k) !== "")
              .map((k) => [k, Number(values.get(k))]),
          )
          const body = {
            ...metrics,
            caseId: String(values.get("caseId")),
            arm: String(values.get("arm")),
            valid: values.get("valid") === "true",
            confirmed: values.has("confirmed"),
          } as ImpactObservation
          if (await save<ImpactReceipt>({ path, body })) {
            setSaved(body.caseId + " · " + arms[body.arm])
            form.reset()
          }
        }}
      >
        <fieldset className="report-filters" disabled={pending}>
          <legend>{t("One attempt", "Một lần xử lý")}</legend>
          <label className="field">
            {t("Case ID", "Mã hồ sơ")}
            <input name="caseId" required pattern="SYN-[0-9]{6}" placeholder="SYN-000001" />
          </label>
          <label className="field">
            {t("Method", "Phương pháp")}
            <select name="arm" required>
              {Object.entries(arms).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            {t("Outcome", "Kết quả")}
            <select name="valid" required defaultValue="">
              <option value="">—</option>
              <option value="true">{t("Valid", "Hợp lệ")}</option>
              <option value="false">{t("Failed", "Thất bại")}</option>
            </select>
          </label>
          {Object.entries(fields).map(([k, label]) => {
            const optional = k === "leadSeconds" || k === "readySeconds"
            return (
              <label className="field" key={k}>
                {label}
                {optional && t(" (optional)", " (tùy chọn)")}
                <input
                  type="number"
                  name={k}
                  min={k === "rows" || k === "elapsedSeconds" ? 1 : 0}
                  max={k.endsWith("Seconds") ? 2592000 : k.endsWith("Vnd") ? 100000000 : 100000}
                  required={!optional}
                />
              </label>
            )
          })}
        </fieldset>
        <label>
          <input type="checkbox" name="confirmed" required />{" "}
          {t(
            "I confirm consent for this synthetic case and the measured values.",
            "Tôi xác nhận được phép dùng hồ sơ giả lập này và đã kiểm tra số đo.",
          )}
        </label>
        <Button type="submit" disabled={pending}>
          {t("Record observation", "Lưu lần đo")}
        </Button>
        {saved && (
          <p role="status">
            {t("Recorded", "Đã lưu")} · {saved}
          </p>
        )}
        {failedStatus === 409 ? (
          <p role="alert">
            {t(
              "Duplicate method or inconsistent case labels.",
              "Trùng phương pháp hoặc nhãn hồ sơ không nhất quán.",
            )}
          </p>
        ) : (
          feedback
        )}
      </form>
    </details>
  )
}

function Method({ data: a }: { data: ImpactArm }) {
  const { t, mean, cost, rate, fields, arms } = useLabels()
  const n = a.attempts
  return (
    <section className="panel stack">
      <h4>{arms[a.arm]}</h4>
      <strong>
        {t("Valid", "Hợp lệ")} {rate(a.valid, n)} · {t("Failed", "Thất bại")} {n - a.valid}
      </strong>
      {n > 0 && (
        <dl className="impact-list">
          {Object.entries({
            [t("Active (s), mean [range]", "Thao tác (giây), TB [khoảng]")]:
              `${mean(a.activeSeconds, n)} [${a.minActiveSeconds}–${a.maxActiveSeconds}]`,
            [fields.reviewSeconds]: mean(a.reviewSeconds, n),
            [fields.procurementSeconds]: mean(a.procurementSeconds, n),
            [fields.checkingSeconds]: mean(a.checkingSeconds, n),
            [fields.correctionSeconds]: mean(a.correctionSeconds, n),
            [fields.aiWaitSeconds]: mean(a.aiWaitSeconds, n),
            [fields.elapsedSeconds]: mean(a.elapsedSeconds, n),
            [t("Valid elapsed (s)", "Toàn trình hợp lệ (giây)")]: mean(a.validElapsedSeconds, a.valid),
            [fields.readySeconds]: `${mean(a.readySeconds, a.readyCount)} (n=${a.readyCount})`,
            [fields.leadSeconds]: `${mean(a.leadSeconds, a.leadCount)} (n=${a.leadCount})`,
            [fields.autoMatched]: rate(a.autoMatched, a.rows),
            [fields.reviewed]: rate(a.reviewed, a.rows),
            [fields.detected]: rate(a.detected, a.knownDiscrepancies),
            [t("Missed / false alarms", "Bỏ sót / báo sai")]: `${a.missed} / ${a.falsePositives}`,
            [fields.rework]: rate(a.rework, a.rows),
            [t("AI / valid (VND)", "AI / hồ sơ hợp lệ (VND)")]: cost(a.aiVnd, a.valid),
            [t("AI + labor / valid (VND)", "AI + công / hồ sơ hợp lệ (VND)")]: cost(
              a.aiVnd + a.laborVnd,
              a.valid,
            ),
          }).map(([key, value]) => (
            <div key={key}>
              <dt>{key}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  )
}

export function Impact({ filters }: { filters: Record<string, string> }) {
  const { w, session } = useApp()
  const { t, mean, rate, fields } = useLabels()
  const [matched, setMatched] = useState(true)
  const report = useResource<ImpactReport>(path, filters)
  const d = report.data?.data
  return (
    <section className="stack" data-testid="impact">
      <h2>{t("Processing outcomes", "Kết quả xử lý")}</h2>
      <Results query={report}>
        {d && (
          <>
            <p>
              {t(
                "UTC creation cohort, current outcomes. Elapsed means in seconds include waiting. Readiness uses the last successful match or review for ready or applied documents. Lead ends at first posted receipt.",
                "Theo ngày tạo UTC và trạng thái hiện tại. Thời gian trung bình tính bằng giây gồm cả chờ. Mốc sẵn sàng lấy lần khớp thành công hoặc duyệt cuối của chứng từ sẵn sàng hoặc đã áp dụng. Thời gian mua kết thúc khi ghi nhận lần nhận hàng đầu tiên.",
              )}
            </p>
            <dl className="report-metrics">
              {[
                [
                  fields.readySeconds,
                  mean(d.documentSeconds, d.readyDocuments),
                  d.readyDocuments,
                  d.documents,
                ],
                [fields.leadSeconds, mean(d.orderSeconds, d.receivedOrders), d.receivedOrders, d.orders],
                [
                  t("Review resolution (s)", "Đến khi duyệt xong (giây)"),
                  mean(d.reviewSeconds, d.resolvedReviews),
                  d.resolvedReviews,
                  d.reviews,
                ],
              ].map(([label, value, count, total]) => (
                <div className="panel" key={label}>
                  <dt>
                    {label} ({count}/{total})
                  </dt>
                  <dd>{value}</dd>
                </div>
              ))}
              <div className="panel">
                <dt>{fields.autoMatched}</dt>
                <dd>{rate(d.autoMatched, d.rows)}</dd>
              </div>
              <div className="panel">
                <dt>{fields.reviewed}</dt>
                <dd>{rate(d.reviewed, d.rows)}</dd>
              </div>
              <div className="panel">
                <dt>
                  {t("Estimated AI (µUSD)", "AI ước tính (µUSD)")} · n={d.calls}
                </dt>
                <dd>{d.calls ? d.estimatedMicroUsd : "—"}</dd>
              </div>
            </dl>
            <h3>
              {t("Synthetic study", "Nghiên cứu giả lập")} · {t("Complete cases", "Hồ sơ đủ ba phương pháp")}{" "}
              {d.triplets}/{d.cases}
            </h3>
            <p>
              {t(
                "Descriptive only. Means per attempt include failures. Costs include all attempts, with labor rounded per attempt. Dashes indicate missing denominators. Observed ranges do not establish performance.",
                "Chỉ mô tả mẫu. Trung bình mỗi lần và chi phí gồm cả lần thất bại. Tiền công làm tròn theo từng lần. Dấu gạch chỉ thiếu mẫu số. Khoảng quan sát chưa chứng minh hiệu quả.",
              )}
            </p>
            <label>
              <input type="checkbox" checked={matched} onChange={(e) => setMatched(e.target.checked)} />{" "}
              {t("Only cases with all three methods", "Chỉ hồ sơ đủ ba phương pháp")}
            </label>
            <div className="report-bento">
              {(matched ? d.matchedArms : d.allArms).map((a) => (
                <Method key={a.arm} data={a} />
              ))}
            </div>
            {w.permissions?.includes("evaluation.manage") && <Capture key={session.tenant} />}
          </>
        )}
      </Results>
    </section>
  )
}
