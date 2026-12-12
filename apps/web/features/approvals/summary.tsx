import { formatVnd } from "@/lib/design/money"
import type { Order, StockAction } from "@/lib/model"
import { useApp } from "@/lib/app"
import { validOrder } from "@/features/purchasing/calculations"
import { ChartPie, Wallet, ChartNoAxesCombined } from "lucide-react"

export type Item = Order | StockAction
export type Decision = "SUBMITTED" | "APPROVED" | "REJECTED"
export const state = (i: Item): Decision =>
  i.status === "REJECTED" ? "REJECTED" : i.status === "SUBMITTED" ? "SUBMITTED" : "APPROVED"
const colors = [
  "var(--chart-1)",
  "var(--chart-2)",
  "var(--chart-4)",
  "var(--chart-3)",
  "var(--chart-5)",
  "var(--chart-6)",
]
export function Summary({ items }: { items: Item[] }) {
  const { t, w, locale } = useApp()
  const total = items.length
  const pending = items.filter((i) => state(i) === "SUBMITTED")
  const resolved = total - pending.length
  const orders = pending.filter((i): i is Order => "lines" in i && validOrder(w, i))
  const sum = orders.reduce((v, o) => v + BigInt(o.total), 0n)
  const allocation = w.warehouses
    .map((h) => ({
      name: h.name,
      value: orders.filter((o) => o.warehouse === h.id).reduce((v, o) => v + BigInt(o.total), 0n),
    }))
    .filter((h) => h.value > 0n)
  const labels = [t("Pending", "Chờ duyệt"), t("Approved", "Đã duyệt"), t("Rejected", "Từ chối")]
  const data = [
    pending.length,
    items.filter((i) => state(i) === "APPROVED").length,
    items.filter((i) => state(i) === "REJECTED").length,
  ]
  const denominator = total || 1
  const pct = Math.round((100 * resolved) / denominator)
  return (
    <section
      className="ap-summary"
      aria-label={t("All approvals in this organization", "Tất cả yêu cầu của tổ chức")}
    >
      <div className="frame">
        <h2>
          <ChartPie />
          {t("Approval status", "Trạng thái duyệt")}
        </h2>
        <div className="ap-inset ap-chart">
          <div className="ap-ring">
            <svg viewBox="0 0 112 112" aria-hidden="true">
              <circle
                cx="56"
                cy="56"
                r="47"
                fill="none"
                stroke={total ? "var(--background)" : "var(--chart-track)"}
                strokeWidth="15"
              />
              {data.map(
                (count, i) =>
                  count > 0 && (
                    <circle
                      key={i}
                      cx="56"
                      cy="56"
                      r="47"
                      pathLength="100"
                      strokeWidth="15"
                      fill="none"
                      stroke={colors[i]}
                      transform="rotate(-90 56 56)"
                      strokeDasharray={
                        Math.max(0.01, (100 * count) / denominator - (count === total ? 0 : 0.65)) + " 100"
                      }
                      strokeDashoffset={(-data.slice(0, i).reduce((s, n) => s + n, 0) * 100) / denominator}
                    />
                  ),
              )}
            </svg>
            <div>
              <strong>{total ? 100 - pct + "%" : "—"}</strong>
              <small>{labels[0]}</small>
            </div>
          </div>
          <div className="ap-legend">
            {labels.map((name, i) => (
              <div key={name}>
                <i className={"ap-segment-" + i} />
                {name}
                <b>{data[i]}</b>
              </div>
            ))}
          </div>
        </div>
      </div>
      <div className="frame">
        <h2>
          <Wallet />
          {t("Pending value", "Giá trị chờ duyệt")}
        </h2>
        <div className="ap-inset ap-value">
          <div>
            <strong data-testid="exact-total-vnd">{formatVnd(sum, locale)}</strong>
            <small className="muted">
              {orders.length} {t("eligible purchase orders", "đơn mua đủ điều kiện")} ·{" "}
              {t("including tax", "gồm thuế")}
            </small>
          </div>
          <div className="ap-bar" aria-hidden="true">
            {allocation.map((a, i) => (
              <span
                key={a.name}
                className={"ap-segment-" + ((i + 1) % colors.length)}
                style={{ flexGrow: Number(a.value) }}
              />
            ))}
          </div>
          <div className="ap-alloc">
            {allocation.map((a, i) => (
              <span key={a.name} title={formatVnd(a.value, locale)}>
                <i className={"ap-segment-" + ((i + 1) % colors.length)} />
                {a.name}
                <span className="sr-only">{formatVnd(a.value, locale)}</span>
              </span>
            ))}
            {sum === 0n && t("No eligible orders", "Không có đơn đủ điều kiện")}
          </div>
        </div>
      </div>
      <div className="frame">
        <h2>
          <ChartNoAxesCombined />
          {t("Queue progress", "Tiến độ xử lý")}
        </h2>
        <div className="ap-inset ap-progress">
          <div className="ap-gauge">
            <svg viewBox="0 0 216 110" aria-hidden="true">
              {Array.from({ length: 36 }, (_, i) => (
                <line
                  key={i}
                  x1="4"
                  y1="106"
                  x2="22"
                  y2="106"
                  strokeWidth="6"
                  stroke={i < Math.round(pct * 0.36) ? "var(--primary)" : "var(--chart-track)"}
                  transform={"rotate(" + (i + 0.5) * 5 + " 108 106)"}
                />
              ))}
            </svg>
            <div>
              <strong>{total ? pct + "%" : "—"}</strong>
              <small>{total ? t("Resolved", "Đã xử lý") : t("No approvals", "Chưa có yêu cầu")}</small>
            </div>
          </div>
          <small>
            <b>
              {resolved} / {total}
            </b>{" "}
            {t("resolved", "đã xử lý")} <span>·</span> <b>{pending.length}</b> {t("remaining", "còn lại")}
          </small>
        </div>
      </div>
    </section>
  )
}
