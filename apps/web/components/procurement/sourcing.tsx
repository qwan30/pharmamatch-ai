"use client"
import Link from "next/link"
import { useState } from "react"
import { Calculator } from "lucide-react"
import { useApp } from "@/lib/app"
import { formatVnd } from "@/lib/design/money"
import type {
  CommitSourcingPlanInput,
  PurchaseRequest,
  SourcingCommitResult,
  SourcingPlanPreview,
  SourcingPreviewLine,
} from "@/lib/core.generated"
import { Button, Badge, Empty } from "@/components/ui"
import { useSave } from "@/components/catalog/api"
import { Grid } from "@/components/catalog/shared"
import { reason } from "@/components/catalog/reasons"

const cappedStrategy = "LOWEST_LANDED_COST"

export function Sourcing({ request, refresh }: { request: PurchaseRequest; refresh: () => unknown }) {
  const { t, notify } = useApp()
  const { save, pending, feedback, failedStatus } = useSave()
  const [strategy, setStrategy] = useState("LOWEST_TOTAL_VND")
  const [limit, setLimit] = useState("")
  const [preview, setPreview] = useState<SourcingPlanPreview>()
  const [stale, setStale] = useState(false)
  const capped = strategy === cappedStrategy
  const blocked = failedStatus !== undefined && failedStatus < 500
  const path = "purchase-requests/" + request.id + "/sourcing/"

  async function calculate() {
    setPreview(undefined)
    setStale(false)
    const result = await save<SourcingPlanPreview>({
      path: path + "preview",
      body: capped ? { strategy, budgetVnd: limit } : { strategy },
    })
    if (!result) return
    if (
      result.requestId !== request.id ||
      result.requestVersion !== request.version ||
      result.strategy !== strategy ||
      (capped &&
        (result.budgetVnd !== limit || !result.recommendationHash || result.remainingBudgetVnd === undefined))
    ) {
      setStale(true)
      return
    }
    setPreview(result)
  }

  async function confirm(plan: SourcingPlanPreview) {
    const body: CommitSourcingPlanInput = {
      strategy: plan.strategy,
      ...(capped && {
        budgetVnd: plan.budgetVnd,
        recommendationHash: plan.recommendationHash,
      }),
      allocations: plan.lines.flatMap((line) =>
        line.proposedAllocations.map(({ requestLineId, offerId, offerRevisionId, allocatedPacks }) => ({
          requestLineId,
          offerId,
          offerRevisionId,
          allocatedPacks,
        })),
      ),
    }
    const result = await save<SourcingCommitResult>({
      path: path + "commit",
      version: plan.requestVersion,
      body,
    })
    if (result) {
      setPreview(undefined)
      notify(
        t(
          `Created ${result.purchaseOrders.length} draft purchase order(s).`,
          `Đã tạo ${result.purchaseOrders.length} đơn mua hàng nháp.`,
        ),
      )
    }
  }

  return (
    <section className="panel stack" aria-label={t("Sourcing", "Chọn nguồn")}>
      <h2>{t("Compare supplier offers", "So sánh báo giá nhà cung cấp")}</h2>
      <form
        className="master-group"
        onSubmit={(event) => {
          event.preventDefault()
          void calculate()
        }}
      >
        <label className="field">
          {t("Sourcing strategy", "Chiến lược chọn nguồn")}
          <select
            name="strategy"
            value={strategy}
            disabled={pending}
            onChange={(event) => {
              setPreview(undefined)
              setStrategy(event.target.value)
            }}
          >
            <option value="LOWEST_TOTAL_VND">{t("Price first", "Ưu tiên giá")}</option>
            <option value="FASTEST_LEAD">{t("Fastest delivery", "Giao nhanh nhất")}</option>
            <option value={cappedStrategy}>
              {t("Within budget · verified quotes", "Theo hạn mức · báo giá đã xác minh")}
            </option>
          </select>
        </label>
        {capped && (
          <label className="field">
            {t("Spending limit (VND)", "Hạn mức mua (VND)")}
            <input
              name="budgetVnd"
              inputMode="numeric"
              required
              disabled={pending}
              maxLength={9}
              pattern="([1-9][0-9]{0,7}|[1-4][0-9]{8}|500000000)"
              title={t("1 to 500,000,000, digits only", "1 đến 500.000.000, chỉ nhập chữ số")}
              value={limit}
              onChange={(event) => {
                setPreview(undefined)
                setLimit(event.target.value)
              }}
            />
          </label>
        )}
        <Button type="submit" disabled={pending}>
          <Calculator aria-hidden="true" />
          {t("Preview sourcing", "Xem trước chọn nguồn")}
        </Button>
      </form>
      {capped && (
        <p className="small muted">
          {t(
            "Enter up to 500,000,000 VND for all suppliers, including tax and freight. Offers are ranked by delivered cost per pack in request order. This limit does not reserve funds.",
            "Nhập tối đa 500.000.000 VND cho tất cả nhà cung cấp, gồm thuế và phí vận chuyển. Xếp hạng theo chi phí mỗi hộp đến kho, lần lượt theo dòng yêu cầu. Hạn mức này không giữ tiền.",
          )}
        </p>
      )}
      {feedback}
      {stale && (
        <div className="notice warning between" role="alert">
          {t(
            "The request and preview differ. Reload to recalculate.",
            "Yêu cầu và bản xem trước không khớp. Tải lại để tính lại.",
          )}
          <Button
            variant="outline"
            onClick={() => {
              setStale(false)
              void refresh()
            }}
          >
            {t("Reload", "Tải lại")}
          </Button>
        </div>
      )}
      {preview && !blocked && (
        <SourcingPreview plan={preview} pending={pending} confirm={() => void confirm(preview)} />
      )}
    </section>
  )
}

export function SourcingPreview({
  plan,
  pending,
  confirm,
}: {
  plan: SourcingPlanPreview
  pending: boolean
  confirm: () => void
}) {
  const { t, locale } = useApp()
  const partial = plan.lines.some((line) => line.unallocatedPacks > 0)
  const hasPacks = plan.lines.some((line) => line.proposedAllocations.length > 0)
  return (
    <section
      className="stack"
      data-testid="sourcing-preview"
      aria-label={t("Sourcing plan preview", "Xem trước kế hoạch chọn nguồn")}
    >
      <div className="between">
        <h3>{t("Sourcing plan preview", "Xem trước kế hoạch chọn nguồn")}</h3>
        <span className="small muted">
          {plan.asOfDate} · {plan.supplierCount} {t("supplier(s)", "nhà cung cấp")}
        </span>
      </div>
      {plan.warnings.length > 0 && (
        <div role="status" className="notice warning">
          {plan.warnings.map((code) => reason(code, t) ?? code).join(" · ")}
        </div>
      )}
      <div className="between sourcing-confirm">
        <div>
          <div className="small muted">{t("Total across suppliers", "Tổng tiền các nhà cung cấp")}</div>
          <strong className="proc-metric-value" data-testid="sourcing-total">
            {formatVnd(plan.totalVnd, locale)}
          </strong>
        </div>
        {plan.remainingBudgetVnd && plan.budgetVnd && (
          <div>
            <div className="small muted">{t("Remaining / limit", "Còn lại / hạn mức")}</div>
            <strong className="numeric">
              {formatVnd(plan.remainingBudgetVnd, locale)} / {formatVnd(plan.budgetVnd, locale)}
            </strong>
          </div>
        )}
      </div>
      {plan.budgetVnd && (
        <div className="notice" data-testid="basket-comparison">
          <strong>
            {t("Estimated savings vs fastest delivery", "Tiết kiệm dự kiến so với giao nhanh nhất")}
          </strong>
          {plan.fastestTotalVnd && plan.savingsVnd ? (
            <p>
              {formatVnd(plan.savingsVnd, locale)} ·{" "}
              {t("Fastest plan for the same quantities", "Phương án nhanh nhất với cùng số lượng")}{" "}
              {formatVnd(plan.fastestTotalVnd, locale)}
            </p>
          ) : (
            <p>{t("No distinct basket with the same quantities within budget.", "Không có giỏ hàng khác cùng số lượng trong hạn mức.")}</p>
          )}
          <span className="small">
            {t(
              "Each line uses the lowest delivered price per feasible pack first. Stock is shown separately from net demand.",
              "Mỗi dòng ưu tiên giá giao đến kho thấp nhất mỗi hộp đủ điều kiện. Tồn kho hiển thị riêng với nhu cầu ròng.",
            )}
          </span>
        </div>
      )}
      {plan.lines.map((line) => (
        <OfferComparison key={line.requestLineId} line={line} />
      ))}
      <div className="proc-summary">
        {[
          [t("Subtotal", "Tạm tính"), plan.subtotalVnd],
          [t("Discount", "Chiết khấu"), plan.discountVnd],
          [t("Tax", "Thuế"), plan.taxVnd],
          [t("Freight", "Phí vận chuyển"), plan.shippingVnd],
        ].map(([label, amount]) => (
          <div className="proc-metric-inner" key={label}>
            <span className="small muted">{label}</span>
            <strong className="numeric">{formatVnd(amount, locale)}</strong>
          </div>
        ))}
      </div>
      <div className="row">
        <Button
          variant="approve"
          data-testid="confirm-sourcing"
          disabled={pending || !hasPacks}
          onClick={confirm}
        >
          {partial
            ? t("Create partial drafts", "Tạo đơn nháp một phần")
            : t("Create draft orders", "Tạo đơn mua nháp")}
        </Button>
      </div>
    </section>
  )
}

function OfferComparison({ line }: { line: SourcingPreviewLine }) {
  const { t, locale } = useApp()
  const unknown = t("Unknown", "Chưa rõ")
  const allocations = new Map(line.proposedAllocations.map((a) => [a.offerRevisionId, a]))
  return (
    <section className="proc-card-inset stack">
      <div className="between">
        <h3>
          {line.skuCode} · {line.skuName}
        </h3>
        <Badge tone={line.unallocatedPacks > 0 ? "warning" : "success"}>
          {line.unallocatedPacks} {t("packs short", "hộp còn thiếu")}
        </Badge>
      </div>
      <div className="row small">
        <span>
          {t("Demand", "Nhu cầu")} · {line.remainingPacks} {line.orderUnit}
        </span>
        {line.baseUnitsPerOrderPack && (
          <span>
            {line.baseUnitsPerOrderPack} {t("base units per pack", "đơn vị cơ sở mỗi hộp")}
          </span>
        )}
        {line.availableBaseUnits && (
          <strong>
            {t("Available at warehouse", "Tồn kho khả dụng")} · {line.availableBaseUnits}{" "}
            {t("base units", "đơn vị cơ sở")}
          </strong>
        )}
      </div>
      {line.openOrderedPacks !== undefined && (
        <div className="row small" data-testid="demand-exposure">
          <span>
            {t("Other open requests", "Yêu cầu đang mở khác")} · {line.otherOpenRequests ?? 0}
          </span>
          <span>
            {t("Packs outstanding on open orders", "Hộp chưa nhận trên đơn đang mở")} ·{" "}
            {line.openOrderedPacks}
          </span>
          <span>
            {t("Units expiring in 30 days", "Đơn vị hết hạn trong 30 ngày")} · {line.expiringBaseUnits}
          </span>
        </div>
      )}
      {line.warnings.length > 0 && (
        <div className="small">{line.warnings.map((code) => reason(code, t) ?? code).join(" · ")}</div>
      )}
      <Grid
        name={line.skuCode + " · " + t("Supplier offers", "Báo giá nhà cung cấp")}
        rows={line.candidates}
        identify={(c) => c.offerRevisionId}
        columns={[
          [
            t("Supplier / source", "Nhà cung cấp / nguồn"),
            (c) => (
              <>
                <strong>{c.supplierName}</strong>
                <div className="small muted">{c.supplierCode}</div>
                {c.sourceDocumentId && c.sourceRowId && (
                  <Link
                    className="link small"
                    href={"/documents/" + c.sourceDocumentId + "#row-" + c.sourceRowId}
                    title={c.sourceDocumentId + " · " + c.sourceRowId}
                  >
                    {t("Quote", "Báo giá")} {c.sourceDocumentId.slice(0, 8)} · {t("Row", "Dòng")}{" "}
                    {c.sourceRowId.slice(0, 8)}
                  </Link>
                )}
              </>
            ),
          ],
          [
            t("Price / pack", "Giá / hộp"),
            (c) => (
              <>
                {formatVnd(c.priceVndPerOrderPack, locale)}
                <div className="small muted">
                  {c.orderUnit} × {c.baseUnitsPerOrderPack}
                </div>
                {c.trackRecord && (
                  <div className="small">
                    {c.trackRecord.priceDeltaVnd && c.trackRecord.priceDeltaVnd !== "0" && (
                      <strong>
                        {t("Change vs prior", "So với lần trước")}{" "}
                        {formatVnd(c.trackRecord.priceDeltaVnd, locale)}
                      </strong>
                    )}
                    <details data-testid="quote-history">
                      <summary>
                        {t("Price history", "Lịch sử giá")} ({c.trackRecord.priorPrices.length})
                      </summary>
                      {c.trackRecord.priorPrices.length === 0 &&
                        t("No earlier approved quotes", "Chưa có báo giá đã duyệt trước đó")}
                      {c.trackRecord.priorPrices.map((point) => (
                        <div key={point.rowId}>
                          <Link
                            className="link"
                            href={"/documents/" + point.documentId + "#row-" + point.rowId}
                          >
                            {point.day} · {formatVnd(point.priceVnd, locale)}
                          </Link>
                        </div>
                      ))}
                    </details>
                  </div>
                )}
              </>
            ),
            "number",
          ],
          [
            t("Discount / tax", "Chiết khấu / thuế"),
            (c) => (
              <>
                {formatVnd(c.discountVnd, locale)}
                <div className="small muted">
                  {c.taxUnknown ? unknown : (c.taxBps / 100).toLocaleString(locale) + "%"}
                </div>
              </>
            ),
            "number",
          ],
          [
            t("Freight / row", "Phí vận chuyển / dòng"),
            (c) => (c.shippingUnknown ? unknown : formatVnd(c.shippingVnd, locale)),
            "number",
          ],
          [
            t("MOQ / available", "Tối thiểu / sẵn có"),
            (c) => (
              <>
                {c.moq} / {c.availabilityUnknown ? unknown : (c.availableQtySnapshot ?? unknown)}
              </>
            ),
            "number",
          ],
          [
            t("Delivery / validity", "Giao hàng / hiệu lực"),
            (c) => (
              <>
                {c.leadDays} {t("days", "ngày")}
                <div className="small muted">
                  {c.validFrom} – {c.validTo}
                </div>
                {c.trackRecord && (
                  <div
                    className="small"
                    title={t(
                      "Posted receipts with no rejected or quarantined units at this warehouse",
                      "Phiếu nhập đã ghi nhận tại kho này không có hàng bị từ chối hoặc cách ly",
                    )}
                  >
                    {t("Clean receipts", "Phiếu nhập đạt")} ·{" "}
                    {c.trackRecord.receipts
                      ? c.trackRecord.cleanReceipts + "/" + c.trackRecord.receipts
                      : unknown}
                  </div>
                )}
              </>
            ),
          ],
          [
            t("Proposed", "Đề xuất"),
            (c) => {
              const a = allocations.get(c.offerRevisionId)
              if (!a)
                return c.eligible
                  ? t("Eligible", "Hợp lệ")
                  : c.ineligibilityReasons.map((code) => reason(code, t) ?? code).join(" · ")
              return (
                <>
                  <Badge tone="success">
                    {a.allocatedPacks} {t("packs", "hộp")}
                  </Badge>
                  <div className="numeric">{formatVnd(a.landedTotalVnd ?? a.lineTotalVnd, locale)}</div>
                </>
              )
            },
          ],
        ]}
        empty={<Empty title={t("No offers for this SKU", "Chưa có báo giá cho SKU này")} />}
      />
    </section>
  )
}
