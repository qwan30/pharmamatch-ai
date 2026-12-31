import test from "node:test"
import assert from "node:assert/strict"
import { BROWSER_RECORD_FIELDS, buildBrowserRecording } from "./journey.ts"

test("browser recording contains every required field", () => {
  const recording = buildBrowserRecording({
    name: "catalog-and-indexing",
    scope: "wp05-index",
    locale: "vi",
    viewport: { width: 1440, height: 930 },
    status: "passed",
    steps: [{ name: "catalog smoke", status: "passed", ms: 12 }],
    consoleErrors: [],
    failedRequests: [],
    latencyMs: 12,
    traceId: null,
    screenshot: "artifacts/verify/catalog-and-indexing/mobile.png",
  })
  for (const field of BROWSER_RECORD_FIELDS) assert.ok(Object.hasOwn(recording, field), field)
  assert.equal(recording.trace_id, null)
  assert.equal(recording.severity, "none")
  assert.deepEqual(recording.reproduction_steps, ["catalog smoke"])
})

test("recording preserves measured failures without inventing trace data", () => {
  const recording = buildBrowserRecording({
    name: "auth-and-tenant-isolation",
    scope: "wp01-foundation",
    locale: "en",
    viewport: { width: 1440, height: 900 },
    status: "passed",
    steps: [{ name: "denied mutation", status: "passed", ms: 20 }],
    consoleErrors: [],
    failedRequests: ["POST /api/workspace (403)"],
    latencyMs: 20,
    traceId: null,
    screenshot: null,
  })
  assert.deepEqual(recording.failed_requests, ["POST /api/workspace (403)"])
  assert.equal(recording.trace_id, null)
  assert.equal(recording.severity, "warning")
})
