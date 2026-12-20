"use client"
import { useState } from "react"
import Link from "next/link"
import { Results, useDirectory, useSave } from "@/components/catalog/api"
import { Button } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { DecisionPacket, PurchaseRequest, SourcingPlanPreview, Warehouse } from "@/lib/core.generated"
import { reason } from "@/components/catalog/reasons"
import { formatVnd } from "@/lib/design/money"

function mondayVN() {
  const day = new Date(Date.now() + 7 * 3600000)
  day.setUTCDate(day.getUTCDate() - ((day.getUTCDay() + 6) % 7))
  return day.toISOString().slice(0, 10)
}

export function WeeklyForm({ threadId, busy }: { threadId: string; busy: boolean }) {
  const { t, locale } = useApp()
  const { save, pending, feedback } = useSave()
  const [warehouseId, warehouse] = useState("")
  const [requestId, request] = useState("")
  const [weekStartVn, week] = useState(mondayVN)
  const [architecture, method] = useState("D0")
  const [goal, choose] = useState("ANALYZE")
  const [cap, budget] = useState("500000000")
  const warehouses = useDirectory<Warehouse>("warehouses")
  const requests = useDirectory<PurchaseRequest>("purchase-requests", {}, !!warehouseId)
  const open = requests.data?.filter(
    (r) => r.warehouseId === warehouseId && ["OPEN", "PARTIALLY_ALLOCATED"].includes(r.status),
  )
  const amount = Number(cap)
  const validBudget = Number.isSafeInteger(amount) && amount > 0 && amount <= 500000000
  const validWeek = new Date(weekStartVn).getUTCDay() === 1
  const valid = validBudget && validWeek
  const title =
    goal === "ANALYZE"
      ? t("Analyze weekly demand", "Phân tích nhu cầu tuần")
      : t("Prepare a draft proposal", "Chuẩn bị đề xuất nháp")
  return (
    <details className="copilot-history">
      <summary>{t("Weekly purchasing plan", "Kế hoạch mua hàng tuần")}</summary>
      <form
        className="stack"
        onSubmit={async (event) => {
          event.preventDefault()
          if (!valid) return
          await save({
            path: "copilot/threads/" + threadId + "/research-messages",
            body: {
              message: [title, architecture, weekStartVn, formatVnd(amount, locale)].join(" · "),
              locale,
              goal,
              architecture,
              analysisRequest: {
                warehouseId,
                weekStartVn,
                budgetCapVnd: amount,
                ...(requestId ? { requestId } : {}),
              },
            },
          })
        }}
      >
        <Results query={warehouses}>
          <label className="field">
            {t("Planning warehouse", "Kho lập kế hoạch")}
            <select
              required
              value={warehouseId}
              onChange={(e) => {
                warehouse(e.target.value)
                request("")
                choose("ANALYZE")
              }}
            >
              <option value="">{t("Select warehouse", "Chọn kho")}</option>
              {warehouses.data
                ?.filter((w) => w.active)
                .map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name}
                  </option>
                ))}
            </select>
          </label>
        </Results>
        <Results query={requests}>
          <label className="field">
            {t("Request scope", "Phạm vi yêu cầu")}
            <select
              value={requestId}
              onChange={(e) => {
                request(e.target.value)
                choose("ANALYZE")
              }}
            >
              <option value="">{t("All open requests", "Mọi yêu cầu đang mở")}</option>
              {open?.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.requestNo} · {r.title}
                </option>
              ))}
            </select>
          </label>
        </Results>
        <label className="field">
          {t("Quote week starting Monday (Vietnam)", "Thứ Hai đầu tuần báo giá (Việt Nam)")}
          <input required type="date" value={weekStartVn} onChange={(e) => week(e.target.value)} />
        </label>
        {!validWeek && <p role="alert">{t("Choose a Monday.", "Hãy chọn thứ Hai.")}</p>}
        <label className="field">
          {t("Weekly budget (VND)", "Ngân sách tuần (VND)")}
          <input
            required
            type="number"
            min="1"
            max="500000000"
            step="1"
            value={cap}
            onChange={(e) => budget(e.target.value)}
          />
        </label>
        {!validBudget && (
          <p role="alert">{t("Enter a whole amount from 1 to 500,000,000 VND.", "Nhập số nguyên từ 1 đến 500.000.000 VND.")}</p>
        )}
        <label className="field">
          {t("Goal", "Mục tiêu")}
          <select value={goal} onChange={(e) => choose(e.target.value)}>
            <option value="ANALYZE">{t("Analysis only", "Chỉ phân tích")}</option>
            <option value="PROPOSE" disabled={!requestId}>
              {t("Propose a draft for one request", "Đề xuất nháp cho một yêu cầu")}
            </option>
          </select>
        </label>
        <label className="field">
          {t("Method", "Phương pháp")}
          <select value={architecture} onChange={(e) => method(e.target.value)}>
            <option value="D0">D0 · Core</option>
            <option value="S1">S1 · {t("Single agent (research)", "Một tác nhân (nghiên cứu)")}</option>
            <option value="M1">M1 · {t("Multiple agents (research)", "Nhiều tác nhân (nghiên cứu)")}</option>
          </select>
        </label>
        {architecture !== "D0" && (
          <p>
            {t(
              "Requires research mode. Use D0 if disabled.",
              "Cần bật chế độ nghiên cứu. Chọn D0 nếu đang tắt.",
            )}
          </p>
        )}
        <p>
          {t(
            "Weekly plans are advisory. Only a single supplier and request can proceed to draft confirmation. Approval is separate.",
            "Kế hoạch tuần chỉ để tham khảo. Chỉ một nhà cung cấp và một yêu cầu mới có thể xác nhận tạo nháp. Phê duyệt là bước riêng.",
          )}
        </p>
        {feedback}
        <Button
          type="submit"
          disabled={
            !valid ||
            busy ||
            pending ||
            !warehouseId ||
            (!!requestId && !open?.some((r) => r.id === requestId))
          }
        >
          {title}
        </Button>
      </form>
    </details>
  )
}

export function RequestCheck({ packet, id }: { packet: DecisionPacket; id: string }) {
  const { t, locale } = useApp()
  const [current, set] = useState<SourcingPlanPreview>()
  const { save, pending, feedback } = useSave()
  const lines = packet.allocations.filter((a) => a.requestId === id)
  const amount = lines.reduce((n, a) => n + BigInt(a.lineTotalVnd), 0n)
  const fresh = current?.lines.flatMap((line) => line.proposedAllocations) ?? []
  const same =
    fresh.length === lines.length &&
    fresh.every((a) =>
      lines.some(
        (b) =>
          a.requestLineId === b.requestLineId &&
          a.offerRevisionId === b.offerRevisionId &&
          a.allocatedPacks === b.qtyPacks,
      ),
    )
  return (
    <section className="stack">
      <Link className="link" href={"/purchase-requests/" + id}>
        {t("Review in Buyer", "Xem tại Mua hàng")} · {id.slice(0, 8)}
      </Link>
      <p>
        {t("Weekly share", "Phân bổ tuần")} · {formatVnd(String(amount), locale)}
      </p>
      <Button
        variant="outline"
        disabled={pending}
        onClick={async () => {
          set(undefined)
          set(
            await save<SourcingPlanPreview>({
              path: "purchase-requests/" + id + "/sourcing/preview",
              body: { strategy: "LOWEST_LANDED_COST", budgetVnd: String(packet.budgetCapVnd) },
            }),
          )
        }}
      >
        {t("Recalculate this request", "Tính lại yêu cầu này")}
      </Button>
      {feedback}
      {current && (
        <div role="status">
          {same && String(amount) === current.totalVnd
            ? t("Same allocation and total", "Cùng phân bổ và tổng tiền")
            : t("Allocation or total differs", "Phân bổ hoặc tổng tiền khác")}
          <p>
            {t("Current total", "Tổng hiện tại")} · {formatVnd(current.totalVnd, locale)} ·{" "}
            {t("Freight", "Phí vận chuyển")} {formatVnd(current.shippingVnd, locale)}
          </p>
          {current.lines.map((line) => {
            const weekly = lines.filter((a) => a.requestLineId === line.requestLineId)
            return (
              <div key={line.requestLineId}>
                <strong>{line.skuCode}</strong> · {t("Packs short", "Hộp còn thiếu")} {line.unallocatedPacks}
                {line.warnings.map((code) => (
                  <div key={code}>{reason(code, t) ?? code}</div>
                ))}
                {weekly.map((a) => {
                  const offer = line.candidates.find((c) => c.offerRevisionId === a.offerRevisionId)
                  const shared = packet.allocations.some(
                    (b) => b.offerRevisionId === a.offerRevisionId && b.requestLineId !== a.requestLineId,
                  )
                  return (
                    <p key={a.offerRevisionId}>
                      {a.offerRevisionId.slice(0, 8)} × {a.qtyPacks} ·{" "}
                      {shared && t("Shared revision · ", "Dùng chung phiên bản · ")}
                      {offer
                        ? [
                            t("Minimum", "Tối thiểu") + " " + offer.moq,
                            ...offer.ineligibilityReasons.map((code) => reason(code, t) ?? code),
                          ].join(" · ")
                        : t("Offer no longer available", "Báo giá không còn khả dụng")}
                    </p>
                  )
                })}
              </div>
            )
          })}
          {fresh.map((a) => (
            <p key={a.requestLineId + a.offerRevisionId}>
              {a.supplierName} · {a.offerRevisionId.slice(0, 8)} × {a.allocatedPacks}
            </p>
          ))}
        </div>
      )}
    </section>
  )
}
