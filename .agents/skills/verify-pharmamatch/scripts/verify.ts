import { readFileSync, mkdirSync, writeFileSync, existsSync, readdirSync } from "node:fs"
import { execFileSync } from "node:child_process"
import { join, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { parseArgs } from "node:util"
import assert from "node:assert/strict"
import { resolveScopes } from "./scope.mjs"
import { buildBrowserRecording, journey, VisualError, type Step } from "./journey.ts"
import { catalogJourney } from "./catalog.ts"
import { documentsJourney } from "./documents.ts"
import { reviewJourney } from "./review.ts"
import { procurementJourney } from "./procurement.ts"
import { receivingJourney } from "./receiving.ts"
import { invoicingJourney } from "./invoicing.ts"
import { copilotJourney } from "./copilot.ts"

const skill = fileURLToPath(new URL("../", import.meta.url))
const root = resolve(skill, "../../..")
process.chdir(root)
const read = (path: string) => readFileSync(path, "utf8")
const json = (path: string) => JSON.parse(read(path))
const jsonIfPresent = (path: string): unknown => {
  try {
    return existsSync(path) ? json(path) : undefined
  } catch {
    return undefined
  }
}
const collectTraceIds = (value: unknown, ids = new Set<string>()): Set<string> => {
  if (Array.isArray(value)) {
    for (const item of value) collectTraceIds(item, ids)
  } else if (value && typeof value === "object") {
    for (const [key, item] of Object.entries(value)) {
      if ((key === "trace_id" || key === "traceId") && typeof item === "string" && item)
        ids.add(item)
      collectTraceIds(item, ids)
    }
  }
  return ids
}
const failedRequests = (value: unknown): string[] => {
  if (!value || typeof value !== "object") return []
  const object = value as { responses?: unknown; calls?: unknown }
  const requests = Array.isArray(object.responses) ? object.responses : Array.isArray(object.calls) ? object.calls : []
  return requests.flatMap((request) => {
    if (!request || typeof request !== "object") return []
    const item = request as { method?: unknown; path?: unknown; url?: unknown; status?: unknown }
    const status = typeof item.status === "number" ? item.status : 0
    if (status < 400) return []
    const target = typeof item.path === "string" ? item.path : typeof item.url === "string" ? item.url : "unknown"
    return [`${typeof item.method === "string" ? item.method : "UNKNOWN"} ${target} (${status})`]
  })
}
const screenshotReference = (out: string, name: string): string | null => {
  const screenshot = readdirSync(out, { withFileTypes: true })
    .filter((entry) => entry.isFile() && entry.name.toLowerCase().endsWith(".png"))
    .map((entry) => entry.name)
    .sort()[0]
  return screenshot ? join("artifacts/verify", name, screenshot).replaceAll("\\", "/") : null
}
const viewportForScope = (scope: string) =>
  scope === "wp01-foundation" ? { width: 1440, height: 900 } : { width: 1440, height: 930 }
const manifest = json(join(skill, "manifest.json"))
const stamp = () => execFileSync("git", ["rev-parse", "HEAD"], { encoding: "utf8", windowsHide: true }).trim()
const mergeNoProxy = () => {
  const entries = new Set<string>()
  for (const key of ["NO_PROXY", "no_proxy"]) {
    for (const part of (process.env[key] ?? "").split(",")) {
      const trimmed = part.trim()
      if (trimmed) entries.add(trimmed)
    }
  }
  entries.add("127.0.0.1")
  entries.add("localhost")
  const value = [...entries].join(",")
  process.env.NO_PROXY = value
  process.env.no_proxy = value
  return { ...process.env, NO_PROXY: value, no_proxy: value }
}
const env = mergeNoProxy()

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    enabled: { type: "boolean" },
    scope: { type: "string" },
    locale: { type: "string", default: "vi" },
    headed: { type: "boolean" },
    "keep-artifacts": { type: "boolean", default: true },
    "fail-fast": { type: "boolean" },
    "strict-release": { type: "boolean" },
  },
})
const target = values.enabled ? "--enabled" : positionals[0]
assert.equal(positionals.length, values.enabled ? 0 : 1)
assert(values.locale === "vi" || values.locale === "en")
const pending = read(join(root, "docs/release-checklist.md"))
  .split("\n")
  .filter((line) => line.startsWith("| AT-") && line.includes("| pending_wp |"))
  .map((line) => {
    const [, id, scope, status, owner, first_runnable] = line.split("|").map((x) => x.trim())
    return { id, scope, status, owner, first_runnable }
  })
if ((values["strict-release"] || target === "all") && pending.length > 0)
  throw new Error("Release blocked by pending scenarios")
const scopes = resolveScopes(manifest, target, values.scope, values["strict-release"])
if (scopes.some(([key, scope]) => key === "procurement-copilot-and-ai-ops" && scope === "full") &&
    !process.env.PM_VERIFY_COMPARISON) throw new Error("Full verification requires a pinned evaluation comparison")
for (const [name, scope] of scopes) {
  const catalog =
    name === "catalog-and-indexing" && (scope === "wp02-catalog" || scope === "wp05-index" || scope === "full")
  const documents =
    name === "document-ingestion-ocr" &&
    (scope === "wp03-async" || scope === "wp04-extraction" || scope === "full")
  const review = name === "entity-resolution-review" && (scope === "wp06-review" || scope === "full")
  const procurement =
    name === "procurement-sourcing-approvals" && (scope === "wp07-procurement" || scope === "full")
  const receiving = name === "receiving-lots-inventory" && (scope === "wp08-receiving" || scope === "full")
  const invoicing = name === "three-way-invoice-reconcile" && (scope === "wp08-invoicing" || scope === "full")
  const copilot =
    name === "procurement-copilot-and-ai-ops" && (scope === "wp10-copilot-reports" || scope === "full")
  const foundation = name === "auth-and-tenant-isolation" && (scope === "wp01-foundation" || scope === "full")
  if (!catalog && !documents && !review && !procurement && !receiving && !invoicing && !copilot && !foundation)
    throw new Error("No implemented checks for requested scope")
  const out = join(root, "artifacts/verify", name)
  mkdirSync(out, { recursive: true })
  const steps: Step[] = []
  const results: Record<string, unknown> = {
    revision: stamp(),
    scope,
    name,
    locale: values.locale,
    steps,
    pending,
    started: new Date().toISOString(),
    status: "failed",
  }
  const save = (file: string, data: unknown) =>
    writeFileSync(join(out, file), JSON.stringify(data, null, 2) + "\n")
  const start = Date.now()
  let phase = "health"
  try {
    for (const url of [
      "http://127.0.0.1:8181/health/ready",
      "http://127.0.0.1:8182/health/ready",
      "http://127.0.0.1:3180/login",
      "http://127.0.0.1:8180/realms/pharmamatch/.well-known/openid-configuration",
    ]) {
      const r = await fetch(url, { signal: AbortSignal.timeout(10000) })
      assert(r.ok, "Local service unavailable: " + url)
      await r.body?.cancel()
    }
    steps.push({ name: "health", status: "passed", ms: Date.now() - start })
    phase = "api"
    const now = Date.now()
    const win = process.platform === "win32"
    if (copilot) {
      const traceCase = join(out, "trace-case.json")
      writeFileSync(traceCase, "")
      execFileSync(
        "uv",
        [
          "run", "--frozen", "--project", "services/ai", "pytest", "-v",
          "--junitxml=" + join(out, "api-tests.xml"),
          "tests/integration/test_wp09_copilot.py",
          "tests/integration/test_wp10_exports.py",
          "tests/integration/test_p1_trace.py",
        ],
        { windowsHide: true, stdio: "inherit", env: { ...env, PYTEST_ADDOPTS: "", PM_P1_TRACE_CASE: traceCase } },
      )
      const suite = read(join(out, "api-tests.xml"))
      assert(!suite.includes("<skipped"), "Verification requires every Copilot and export scenario")
      assert.match(suite, /name="test_at28/)
      assert.match(suite, /name="test_at29_and_at39/)
      assert.match(suite, /name="test_at29_and_at36/)
      assert.match(suite, /name="test_all_ten_copilot_tools_and_rbac_boundary"/)
      assert.match(suite, /name="test_at35[^"]+\[CSV\]"/)
      assert.match(suite, /name="test_at35[^"]+\[XLSX\]"/)
      assert.match(suite, /name="test_redacted_document_job_and_request_trace"/)
      assert.match(suite, /name="test_ambiguous_request_is_not_a_cross_document_join"/)
      // Core replenishes the shared synthetic administrator's 30-request burst at two per second.
      await new Promise(done => setTimeout(done, 15000))
    } else if (documents) {
      execFileSync(
        "uv",
        [
          "run",
          "--frozen",
          "--project",
          "services/ai",
          "pytest",
          "-v",
          "tests/security/test_wp03_quarantine_and_isolation.py",
        ],
        { windowsHide: true, stdio: "inherit", env },
      )
      for (const fn of ["at06-quarantine-rejections.log", "at01-documents-isolation.log"]) {
        const p = join(root, "artifacts/wp03", fn)
        assert(existsSync(p) && read(p).length > 50, "Missing WP03 evidence log: " + fn)
      }
      if (scope === "wp04-extraction" || scope === "full") {
        execFileSync(
          "uv",
          [
            "run",
            "--frozen",
            "--project",
            "services/ai",
            "pytest",
            "-v",
            "tests/integration/test_wp04_extraction.py",
          ],
          { windowsHide: true, stdio: "inherit", env },
        )
        for (const fn of [
          "at04-xlsx-extraction.log",
          "at05-pdf-photo-routing.log",
          "at30-doc-prompt-injection.log",
          "at33-provider-fault-budget.log",
        ]) {
          const p = join(root, "artifacts/wp04", fn)
          assert(existsSync(p) && read(p).length > 50, "Missing WP04 evidence log: " + fn)
        }
      }
      if (scope === "full") {
        execFileSync(
          "uv",
          [
            "run",
            "--frozen",
            "--project",
            "services/ai",
            "pytest",
            "-v",
            "tests/integration/test_wp05_matching.py",
          ],
          { windowsHide: true, stdio: "inherit", env },
        )
        for (const fn of [
          "at34-at01-index-and-vector-isolation.log",
          "at07-exact-fast-path.log",
          "at08-at09-hard-negatives-and-review.log",
          "at10-typo-and-policy-gate.log",
          "at11-stale-sku-qdrant-degradation.log",
        ]) {
          const p = join(root, "artifacts/wp05", fn)
          assert(existsSync(p) && read(p).length > 50, "Missing WP05 evidence log: " + fn)
        }
      }
      await new Promise((done) => setTimeout(done, 65000))
    } else if (review) {
      const reviewCase = join(out, "review-case.json")
      writeFileSync(reviewCase, "")
      execFileSync(
        "uv",
        [
          "run",
          "--frozen",
          "--project",
          "services/ai",
          "pytest",
          "-v",
          "tests/integration/test_wp06_review.py",
          "tests/integration/test_p0_reliability.py",
          "--junitxml=" + join(out, "review-api.xml"),
        ],
        { windowsHide: true, stdio: "inherit", env: { ...env, PYTEST_ADDOPTS: "", PM_P0_REVIEW_CASE: reviewCase } },
      )
      const checks = read(join(out, "review-api.xml"))
      assert(!checks.includes("<skipped"))
      assert.match(checks, /name="test_mixed_quote_correction_rematches_without_losing_siblings"/)
      assert.match(checks, /name="test_unsupported_summary_stays_held"/)
      assert(read(reviewCase).length > 0)
      for (const fn of [
        "at12-claim-cas-and-rls.log",
        "at13-inv14-correction-and-zero-override.log",
        "at14-at15-exclusion-and-apply.log",
        "at36-revoked-reviewer-denial.log",
      ]) {
        const p = join(root, "artifacts/wp06", fn)
        assert(existsSync(p) && read(p).length > 50, "Missing WP06 evidence log: " + fn)
      }
      await new Promise((done) => setTimeout(done, 65000))
    } else if (procurement) {
      execFileSync(
        "uv",
        [
          "run",
          "--frozen",
          "--project",
          "services/ai",
          "pytest",
          "-v",
          "--junitxml=" + join(out, "api-tests.xml"),
          "tests/integration/test_wp07_procurement.py",
          "tests/integration/test_buyer_journey.py",
        ],
        {
          windowsHide: true, stdio: "inherit",
          env: { ...env, PYTEST_ADDOPTS: "", PM_BUYER_LOCALE: values.locale, PM_BUYER_HEADED: values.headed ? "1" : "0" },
        },
      )
      const suite = read(join(out, "api-tests.xml"))
      assert(!suite.includes("<skipped"), "Every sourcing scenario must run")
      assert.match(suite, /name="test_quote_to_reconciled_invoice"/)
      for (const fn of [
        "at15-purchase-list-apply.log",
        "at16-split-sourcing.log",
        "at17-concurrent-allocation.log",
        "at18-sod-and-two-step-approvals.log",
        "at19-approval-invalidation.log",
        "at20-at01-dispatch-isolation-and-rls.log",
      ]) {
        const p = join(root, "artifacts/wp07", fn)
        assert(existsSync(p) && read(p).length > 50, "Missing WP07 evidence log: " + fn)
      }
      await new Promise((done) => setTimeout(done, 65000))
    } else if (receiving) {
      execFileSync(
        "uv",
        [
          "run",
          "--frozen",
          "--project",
          "services/ai",
          "pytest",
          "-v",
          "-k",
          "test_at21 or test_at23",
          "tests/integration/test_wp08_receiving_inventory_invoicing.py",
        ],
        { windowsHide: true, stdio: "inherit", env },
      )
      for (const fn of [
        "at21-at22-receiving-and-over-receipt.log",
        "at23-at24-inventory-lots-and-sod.log",
      ]) {
        const p = join(root, "artifacts/wp08", fn)
        assert(existsSync(p) && read(p).length > 50, "Missing WP08 evidence log: " + fn)
      }
      await new Promise((done) => setTimeout(done, 65000))
    } else if (invoicing) {
      execFileSync(
        "uv",
        [
          "run",
          "--frozen",
          "--project",
          "services/ai",
          "pytest",
          "-v",
          "-k",
          "test_at15_invoice",
          "tests/integration/test_wp08_receiving_inventory_invoicing.py",
        ],
        { windowsHide: true, stdio: "inherit", env },
      )
      const p = join(root, "artifacts/wp08", "at15-at25-at26-at27-at01-reconcile-and-rls.log")
      assert(existsSync(p) && read(p).length > 50, "Missing WP08 evidence log: at15-at25-at26-at27-at01-reconcile-and-rls.log")
      await new Promise((done) => setTimeout(done, 65000))
    } else {
      execFileSync(
        win ? "py" : "python3",
        [...(win ? ["-3.12"] : []), "scripts/wp01/stack.py", catalog ? "test-catalog" : "test-foundation"],
        { windowsHide: true, stdio: "inherit", env },
      )
      const evidence = join(root, catalog ? "artifacts/wp02" : "artifacts/wp01")
      if (catalog) {
        for (const fn of ["api-response.json", "db-invariants.json"]) save(fn, json(join(evidence, fn)))
        for (const fn of [
          "at02-sku-revision-collision.log",
          "at03-bulk-import-resume.log",
          "catalog-export-formula-check.log",
        ])
          assert(read(join(evidence, fn)).length > 50)
      } else {
        for (const fn of [
          "rls-pgx-pool-reuse-01010.log",
          "revocation-wp01-test.log",
          "idempotency-conflict-test.log",
        ]) {
          assert(existsSync(join(evidence, fn)) && read(join(evidence, fn)).length > 50)
        }
        save(
          "api-response.json",
          ["isolation", "concurrency"].flatMap((f) => json(join(evidence, f + ".json"))),
        )
      }
    }
    steps.push({
      name: copilot
        ? "Copilot ownership, SSE replay, ambiguity, role revocation, proposal confirmation and export safety"
        : documents
        ? scope === "full"
          ? "AT-01, AT-04..AT-11, AT-30, AT-33, AT-34 quarantine, extraction, hybrid matching, G01-G11 gates and Qdrant index assertions"
          : scope === "wp04-extraction"
            ? "AT-04, AT-05, AT-06, AT-30, AT-33 and AT-01 extraction, quarantine, budget and isolation assertions"
            : "AT-06 quarantine matrix and AT-01 document/job/signed-URL/SSE isolation assertions"
        : review
          ? "AT-12, AT-13, INV-14, AT-14, AT-15, AT-36 and AT-01 HITL review center, zero-override, correction, apply and 43 FORCE RLS assertions"
          : procurement
            ? "AT-15..AT-20 and AT-01 procurement, split sourcing, concurrent allocation, SoD 2-step approvals, invalidation, simulated dispatch and 52 FORCE RLS assertions"
            : receiving
              ? "AT-21..AT-24 and AT-01 receiving, over-receipt guard, lot inventory ledger, SoD adjustments/returns and 63 FORCE RLS assertions"
              : invoicing
                ? "AT-15, AT-25..AT-27 and AT-01 3-way invoice reconciliation, non-waivable blockers, PO close and 63 FORCE RLS assertions"
                : catalog
                  ? "AT-02, AT-03, AT-16, AT-35 catalog & WP05 index API and SQL assertions"
                  : "AT-01, AT-36, AT-39, INV-04, INV-10 API and SQL assertions",
      status: "passed",
      ms: Date.now() - now,
    })
    phase = "browser"
    const runJourney = copilot
      ? copilotJourney
      : documents
      ? documentsJourney
      : review
        ? reviewJourney
        : procurement
          ? procurementJourney
          : receiving
            ? receivingJourney
            : invoicing
              ? invoicingJourney
              : catalog
                ? catalogJourney
                : journey
    const observed = await runJourney(out, values.locale, !!values.headed, steps)
    Object.assign(results, { axe: observed.scans, consoleErrors: observed.errors, status: "passed" })
    console.log(scope + " passed.", pending.length, "deferred assertions.")
  } catch (e) {
    results.phase = phase
    results.error = (e instanceof Error ? e.message : "Unknown failure").split("\n")[0].slice(0, 180)
    console.error("Failed phase", phase, results.error)
    process.exitCode = e instanceof VisualError ? 3 : phase === "health" ? 2 : 1
  } finally {
    results.durationMs = Date.now() - start
    const browserArtifact = jsonIfPresent(join(out, "browser.json"))
    const traceSource = [
      browserArtifact,
      jsonIfPresent(join(out, "db-invariants.json")),
      jsonIfPresent(join(out, "api-response.json")),
    ]
    const traceIds = new Set<string>()
    for (const source of traceSource) collectTraceIds(source, traceIds)
    const traceId = [...traceIds][0] ?? null
    const failed = failedRequests(browserArtifact)
    const recording = buildBrowserRecording({
      name,
      scope,
      locale: values.locale,
      viewport: viewportForScope(scope),
      status: String(results.status),
      steps,
      consoleErrors: Array.isArray(results.consoleErrors) ? results.consoleErrors as string[] : [],
      failedRequests: failed,
      latencyMs: Number(results.durationMs),
      traceId,
      screenshot: screenshotReference(out, name),
    })
    Object.assign(results, recording)
    save("test-results.json", results)
  }
}
