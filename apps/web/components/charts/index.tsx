import type { ReactNode } from "react"
import { Badge } from "@/components/ui"

export type ChartTone = "olive" | "lavender" | "yellow" | "peach" | "mauve" | "cream"
export type ProgressTone = ChartTone | "success" | "warning" | "danger"

export function bigintPercent(part: string | bigint, whole: string | bigint): number | null {
  try {
    const num = typeof part === "bigint" ? part : BigInt(part)
    const den = typeof whole === "bigint" ? whole : BigInt(whole)
    if (den <= 0n || num < 0n) return null
    return Number((num * 1000n) / den) / 10
  } catch {
    return null
  }
}

export function ratioPercent(part: number, whole: number): number | null {
  if (!Number.isFinite(part) || !Number.isFinite(whole) || whole <= 0 || part < 0) return null
  return Math.round((part / whole) * 1000) / 10
}

export type ProportionalSegment = {
  key: string
  label: string
  value: number
  displayValue?: string
  weight?: number
  tone: ChartTone
}

export function ProportionalBar({
  label,
  segments,
  emptyLabel,
  locale,
}: {
  label: string
  segments: ProportionalSegment[]
  emptyLabel: string
  locale: "en" | "vi"
}) {
  const formatter = new Intl.NumberFormat(locale === "vi" ? "vi-VN" : "en-US")
  const weights = segments.map((seg) => Math.max(0, seg.weight ?? seg.value))
  const totalWeight = weights.reduce((sum, w) => sum + w, 0)

  if (totalWeight <= 0) {
    return (
      <div className="pm-bar-wrap" aria-label={label}>
        <div className="pm-bar" aria-hidden="true" />
        <p className="small muted">{emptyLabel}</p>
      </div>
    )
  }

  return (
    <div className="pm-bar-wrap" role="group" aria-label={label}>
      <div className="pm-bar" aria-hidden="true">
        {segments.map((seg, i) =>
          weights[i] > 0 ? (
            <span
              key={seg.key}
              className={"pm-bar-seg pm-fill-" + seg.tone}
              style={{ flexGrow: weights[i] }}
            />
          ) : null,
        )}
      </div>
      <ul className="pm-bar-legend">
        {segments.map((seg, i) => {
          const pct = ((100 * weights[i]) / totalWeight).toFixed(1) + "%"
          return (
            <li className="pm-bar-legend-row" key={seg.key}>
              <span className="pm-bar-legend-label">
                <span className={"pm-swatch pm-fill-" + seg.tone} aria-hidden="true" />
                <span>{seg.label}</span>
              </span>
              <span className="pm-bar-legend-values">
                <strong>{seg.displayValue ?? formatter.format(seg.value)}</strong>
                <span className="small muted pm-bar-pct">{pct}</span>
              </span>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export function StageProgressBar({
  label,
  valueText,
  percent,
  tone = "olive",
  meta,
}: {
  label: string
  valueText: string
  percent: number | null
  tone?: ProgressTone
  meta?: string
}) {
  const clamped = percent === null ? 0 : Math.max(0, Math.min(100, percent))
  const ariaValueNow = Math.round(clamped)
  const pctLabel = percent === null ? "—" : percent.toFixed(1) + "%"

  return (
    <div className="pm-progress">
      <div className="pm-progress-head">
        <span className="pm-progress-label">{label}</span>
        <strong className="numeric pm-progress-val">{valueText}</strong>
      </div>
      <div
        className="pm-progress-track"
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={ariaValueNow}
        aria-valuetext={percent === null ? valueText : `${valueText} (${pctLabel})`}
      >
        <span className={"pm-progress-fill pm-fill-" + tone} style={{ width: `${clamped}%` }} />
      </div>
      <div className="pm-progress-foot small muted">
        <span>{meta ?? ""}</span>
        <span className="numeric">{pctLabel}</span>
      </div>
    </div>
  )
}

export type DonutSegment = {
  key: string
  label: string
  count: number
  tone: 0 | 1 | 2 | 3 | 4 | 5
}

export function StatusDonut({
  centerValue,
  centerLabel,
  segments,
  emptyLabel,
}: {
  centerValue: string
  centerLabel: string
  segments: DonutSegment[]
  emptyLabel?: string
}) {
  const total = segments.reduce((sum, seg) => sum + Math.max(0, seg.count), 0)
  const denominator = total || 1

  return (
    <div className="pm-donut-wrap">
      <div className="pm-donut-ring">
        <svg viewBox="0 0 112 112" aria-hidden="true">
          <circle
            cx="56"
            cy="56"
            r="47"
            fill="none"
            className={total ? "pm-stroke-bg" : "pm-stroke-track"}
            strokeWidth="15"
          />
          {segments.map(
            (seg, i) =>
              seg.count > 0 && (
                <circle
                  key={seg.key}
                  cx="56"
                  cy="56"
                  r="47"
                  pathLength={100}
                  strokeWidth="15"
                  fill="none"
                  className={"pm-stroke-" + seg.tone}
                  transform="rotate(-90 56 56)"
                  strokeDasharray={
                    Math.max(0.01, (100 * seg.count) / denominator - (seg.count === total ? 0 : 0.65)) + " 100"
                  }
                  strokeDashoffset={
                    (-segments.slice(0, i).reduce((sum, prev) => sum + Math.max(0, prev.count), 0) * 100) /
                    denominator
                  }
                />
              ),
          )}
        </svg>
        <div className="pm-donut-center">
          <strong>{centerValue}</strong>
          <small>{total === 0 && emptyLabel ? emptyLabel : centerLabel}</small>
        </div>
      </div>
      <ul className="pm-donut-legend">
        {segments.map((seg) => (
          <li key={seg.key}>
            <i className={"pm-donut-swatch pm-seg-" + seg.tone} aria-hidden="true" />
            <span>{seg.label}</span>
            <b>{seg.count}</b>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function ProgressGauge({
  numerator,
  denominator,
  label,
  caption,
  emptyLabel,
}: {
  numerator: number
  denominator: number
  label: string
  caption: ReactNode
  emptyLabel: string
}) {
  const valid = Number.isFinite(numerator) && Number.isFinite(denominator) && denominator > 0
  const bounded = valid ? Math.max(0, Math.min(denominator, numerator)) : 0
  const pct = valid ? Math.round((100 * bounded) / denominator) : null
  const activeTicks = pct === null ? 0 : Math.round(pct * 0.36)

  return (
    <div className="pm-gauge-wrap">
      <div className="pm-gauge">
        <svg viewBox="0 0 216 110" aria-hidden="true">
          {Array.from({ length: 36 }, (_, i) => (
            <line
              key={i}
              x1="4"
              y1="106"
              x2="22"
              y2="106"
              strokeWidth="6"
              className={i < activeTicks ? "pm-tick-active" : "pm-tick-track"}
              transform={"rotate(" + (i + 0.5) * 5 + " 108 106)"}
            />
          ))}
        </svg>
        <div className="pm-gauge-center">
          <strong>{pct === null ? "—" : `${pct}%`}</strong>
          <small>{pct === null ? emptyLabel : label}</small>
        </div>
      </div>
      <small className="pm-gauge-caption">{caption}</small>
    </div>
  )
}

export function DeltaPill({
  value,
  text,
  direction,
}: {
  value: number | null
  text: string
  direction: "higher-is-better" | "lower-is-better" | "neutral"
}) {
  let tone: "neutral" | "success" | "danger" = "neutral"
  if (value !== null && Number.isFinite(value) && value !== 0 && direction !== "neutral") {
    const improved =
      (direction === "higher-is-better" && value > 0) || (direction === "lower-is-better" && value < 0)
    tone = improved ? "success" : "danger"
  }
  return <Badge tone={tone}>{text}</Badge>
}
