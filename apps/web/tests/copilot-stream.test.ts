import { afterEach, expect, it, vi } from "vitest"
import { analyzeDecisionPacketFlags, isStaleProposalState } from "@/components/copilot/decision-packet"
import { buildTurnStreamUrl, subscribeTurn } from "@/components/copilot/stream"
import type { DecisionPacket } from "@/lib/core.generated"

afterEach(() => { vi.useRealTimers() })

it("coalesces tool events into one refresh and stops after completion", () => {
  vi.useFakeTimers()
  const stream = { onmessage: null, close: vi.fn() } as Pick<EventSource, "onmessage" | "close">
  const refresh = vi.fn()
  const ids: string[] = []
  const stop = subscribeTurn(stream, refresh, (id) => ids.push(id))
  const send = (type: string, id?: number) =>
    stream.onmessage?.call(
      stream as EventSource,
      new MessageEvent("message", { data: JSON.stringify({ id, type }) }),
    )
  send("tool.started", 1)
  send("tool.finished", 2)
  expect(ids).toEqual(["1", "2"])
  expect(refresh).not.toHaveBeenCalled()
  vi.advanceTimersByTime(500)
  expect(refresh).toHaveBeenCalledTimes(1)
  send("answer.delta", 3)
  send("turn.completed", 4)
  expect(stream.close).toHaveBeenCalledOnce()
  expect(refresh).toHaveBeenCalledTimes(2)
  stop()
  vi.runAllTimers()
  expect(refresh).toHaveBeenCalledTimes(2)
})

it("cancels queued refreshes on tenant change", () => {
  vi.useFakeTimers()
  const stream = { onmessage: null, close: vi.fn() } as Pick<EventSource, "onmessage" | "close">
  const refresh = vi.fn()
  const stop = subscribeTurn(stream, refresh)
  stream.onmessage?.call(stream as EventSource, new MessageEvent("message", { data: '{"type":"tool.started"}' }))
  stop()
  vi.runAllTimers()
  expect(refresh).not.toHaveBeenCalled()
  expect(stream.close).toHaveBeenCalledOnce()
})

it("builds resume SSE URL and enforces view-only multi-supplier and stale proposal flags", () => {
  const url = buildTurnStreamUrl({ threadId: "t-1", turnId: "m-1", tenant: "org-1", lastEventId: "7" })
  expect(url).toBe("/api/events?thread=t-1&turn=m-1&tenant=org-1&lastEventId=7")

  const packet: DecisionPacket = {
    status: "FEASIBLE",
    certificate: "OPTIMAL",
    scope: { warehouseId: "wh-1", weekStartVn: "2026-12-07", asOf: "2026-12-10T04:00:00Z" },
    asOf: "2026-12-10T04:00:00Z",
    budgetCapVnd: 500000000,
    totalVnd: "450000000",
    remainingBudgetVnd: "50000000",
    isMultiSupplier: true,
    draftEligible: true,
    allocations: [],
    reasons: [],
    permittedScope: ["wh-1"],
    nextSteps: ["Review multi-supplier recommendation manually."],
    evidenceRefs: [
      { label: "Offer", href: "/offers/111", asOf: "2026-12-10T04:00:00Z" },
      { label: "Evil", href: "https://evil.example", asOf: "2026-12-10T04:00:00Z" },
    ],
    readCount: 3,
    permittedCount: 5,
    truncated: true,
  }
  const flags = analyzeDecisionPacketFlags(packet)
  expect(flags.viewOnlyMultiSupplier).toBe(true)
  expect(flags.canConfirmSingleDraft).toBe(false)
  expect(flags.partialRead).toBe(true)
  expect(flags.safeEvidenceCount).toBe(1)
  expect(flags.droppedEvidenceCount).toBe(1)
  expect(isStaleProposalState("STALE")).toBe(true)
  expect(isStaleProposalState("PENDING_CONFIRMATION")).toBe(false)
})
