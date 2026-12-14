import { afterEach, expect, it, vi } from "vitest"
import { subscribeTurn } from "@/components/copilot/stream"

afterEach(() => { vi.useRealTimers() })

it("coalesces tool events into one refresh and stops after completion", () => {
  vi.useFakeTimers()
  const stream = { onmessage: null, close: vi.fn() } as Pick<EventSource, "onmessage" | "close">
  const refresh = vi.fn()
  const stop = subscribeTurn(stream, refresh)
  const send = (type: string) =>
    stream.onmessage?.call(stream as EventSource, new MessageEvent("message", { data: JSON.stringify({ type }) }))
  send("tool.started")
  send("tool.finished")
  expect(refresh).not.toHaveBeenCalled()
  vi.advanceTimersByTime(500)
  expect(refresh).toHaveBeenCalledTimes(1)
  send("answer.delta")
  send("turn.completed")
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
