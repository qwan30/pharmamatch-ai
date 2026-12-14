import { randomUUID } from "node:crypto"
import { createElement } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { describe, expect, it } from "vitest"
import { bigintPercent, ratioPercent } from "@/components/charts"
import Operations from "@/components/operations"
import Procurement from "@/components/procurement"
import Reporting from "@/components/reporting"
import { AppContext, type App } from "@/lib/app"
import type {
  AIQualityReport,
  ApprovalQueueItem,
  DashboardSummary,
  EvalRun,
  ProcurementReport,
} from "@/lib/core.generated"
import { formatVnd } from "@/lib/design/money"
import { tenantQueryKey } from "@/lib/query/keys"
import { seed } from "@/server/seed"

function renderWithQuery(
  queryClient: QueryClient,
  tenantId: string,
  path: string,
  element: React.ReactElement,
  permissions: string[],
  roles: App["actor"]["roles"] = ["Admin"],
) {
  const w = seed(tenantId)
  const actor = { ...w.members[0]!, roles }
  const app: App = {
    path,
    locale: "en",
    w: { ...w, permissions },
    session: { tenant: tenantId, actor, csrf: "csrf", orgs: [], profiles: [], demo: false },
    actor,
    t: (en) => en,
    date: (iso) => iso,
    money: (val) => formatVnd(val, "en"),
    can: (...r) => r.some((x) => actor.roles.includes(x)),
    pending: false,
    act: async () => null,
    go: () => {},
    notify: () => {},
    setLocale: () => {},
    switchTenant: async () => {},
    logout: async () => {},
    reload: () => {},
  }
  return renderToStaticMarkup(
    createElement(
      QueryClientProvider,
      { client: queryClient },
      createElement(AppContext.Provider, { value: app }, element),
    ),
  )
}

describe("chart math helpers", () => {
  it("handles BigInt VND percentages and zero/negative denominators safely", () => {
    expect(bigintPercent("0", "0")).toBeNull()
    expect(bigintPercent("50", "0")).toBeNull()
    expect(bigintPercent("-10", "100")).toBeNull()
    expect(bigintPercent("not-a-number", "100")).toBeNull()
    expect(bigintPercent("999999999000", "999999999000")).toBe(100)
    expect(bigintPercent("250000000000", "999999999000")).toBe(25)
    expect(bigintPercent("1995000", "6888945")).toBe(28.9)
  })

  it("handles ratioPercent edge cases without NaN or Infinity", () => {
    expect(ratioPercent(0, 0)).toBeNull()
    expect(ratioPercent(-1, 10)).toBeNull()
    expect(ratioPercent(3, 4)).toBe(75)
    expect(ratioPercent(6, 4)).toBe(150)
    expect(ratioPercent(Number.NaN, 10)).toBeNull()
  })
})

describe("Reporting live-mode visualizations and contracts", () => {
  it("renders Dashboard KPIs, action queue, and proportional distribution", () => {
    const qc = new QueryClient()
    const tenantId = randomUUID()
    const summary: DashboardSummary = {
      asOf: "2026-12-14T09:00:00Z",
      openPurchaseOrders: 4,
      postedReceipts: 2,
      purchaseOrdersAwaitingApproval: 3,
      invoiceExceptions: 1,
      reviewBacklog: 5,
      documentsReceived: 7,
      nearExpiryLots: 2,
    }
    qc.setQueryData(tenantQueryKey(tenantId, "master", "dashboard"), {
      data: summary,
      meta: { request_id: "d1", version: 1 },
    })

    const html = renderWithQuery(
      qc,
      tenantId,
      "/dashboard",
      createElement(Reporting),
      ["report.procurement.read", "document.read", "review.read", "po.approve", "invoice.read", "inventory.read"],
    )
    expect(html).toContain("Documents received")
    expect(html).toContain("Action queue")
    expect(html).toContain("Action queue distribution")
    expect(html).toContain("11 items")
    expect(html).toContain("report-kpi-alert")
  })

  it("renders Procurement funnel bars while preserving dt/dd E2E contract", () => {
    const qc = new QueryClient()
    const tenantId = randomUUID()
    const procReport: ProcurementReport = {
      asOf: "2026-12-14T09:00:00Z",
      startDate: "2026-12-01",
      endDate: "2026-12-14",
      orders: 1,
      openOrders: 1,
      committedVnd: "10000000",
      postedReceipts: 1,
      receivedPacks: 20,
      acceptedMerchandiseNetVnd: "5000000",
      acceptedInvoices: 1,
      invoicedVnd: "5250000",
      exceptions: 0,
    }
    qc.setQueryData(tenantQueryKey(tenantId, "master", "reports/procurement"), {
      data: procReport,
      meta: { request_id: "r1", version: 1 },
    })

    const html = renderWithQuery(
      qc,
      tenantId,
      "/reports/procurement",
      createElement(Reporting),
      ["report.procurement.read"],
    )
    expect(html).toContain("Procurement value progression")
    expect(html).toContain("Order &amp; invoice health")
    expect(html).toContain('role="progressbar"')
    expect(html).toContain("50.0%")
    expect(html).toContain("52.5%")
    expect(html).toMatch(/<dt>Orders created<\/dt><dd>1<\/dd>/)
  })

  it("renders AI Quality donut/tokens and handles 0-decision empty state", () => {
    const qc = new QueryClient()
    const tenantId = randomUUID()
    const populated: AIQualityReport = {
      asOf: "2026-12-14T09:00:00Z",
      startDate: "2026-12-01",
      endDate: "2026-12-14",
      documents: 6,
      currentMatchDecisions: 10,
      autoMatched: 7,
      humanReview: 3,
      aiCalls: 12,
      inputTokens: "12000",
      outputTokens: "3000",
      estimatedCostMicroUsd: "4500",
      p95ProviderLatencyMs: 420,
      mode: "OPERATIONAL",
    }
    qc.setQueryData(tenantQueryKey(tenantId, "master", "reports/ai-quality"), {
      data: populated,
      meta: { request_id: "ai1", version: 1 },
    })

    const html = renderWithQuery(
      qc,
      tenantId,
      "/reports/ai-quality",
      createElement(Reporting),
      ["report.ai.read"],
    )
    expect(html).toContain("Match decision split")
    expect(html).toContain("70.0%")
    expect(html).toContain("Token &amp; provider telemetry")
    expect(html).toContain("12,000")

    const emptyQc = new QueryClient()
    emptyQc.setQueryData(tenantQueryKey(tenantId, "master", "reports/ai-quality"), {
      data: {
        ...populated,
        documents: 0,
        currentMatchDecisions: 0,
        autoMatched: 0,
        humanReview: 0,
        aiCalls: 0,
        inputTokens: "0",
        outputTokens: "0",
        estimatedCostMicroUsd: "0",
        p95ProviderLatencyMs: null,
      },
      meta: { request_id: "ai2", version: 1 },
    })
    const emptyHtml = renderWithQuery(
      emptyQc,
      tenantId,
      "/reports/ai-quality",
      createElement(Reporting),
      ["report.ai.read"],
    )
    expect(emptyHtml).toContain("No decisions")
    expect(emptyHtml).toContain("No provider token usage recorded")
  })
})

describe("Evaluations and Approvals live-mode upgrades", () => {
  it("renders Operations Evaluation comparison visuals while preserving exact table cell values", () => {
    const qc = new QueryClient()
    const tenantId = randomUUID()
    const evalId = randomUUID()
    const sha = "a".repeat(64)
    const commitSha = "b".repeat(40)
    const mkMetric = (top1: number, recall: number, mrr: number) => ({
      rows: 16,
      uniquely_matchable: 16,
      top_1: top1,
      recall_at_k: recall,
      mrr,
      review_rows: 2,
      retrieved_without_unique_label: 0,
    })
    const mkVariant = (top1: number, recall: number, mrr: number) => ({
      overall: mkMetric(top1, recall, mrr),
      slices: { "language:vi": mkMetric(top1, recall, mrr) },
    })
    const run: EvalRun = {
      id: evalId,
      version: 1,
      state: "RECORDED",
      createdAt: "2026-12-14T08:00:00Z",
      recordedAt: "2026-12-14T08:01:00Z",
      datasetSha256: sha,
      configSha256: sha,
      commitSha,
      manifestSha256: sha,
      manifest: {
        suite: "matching-comparison",
        profile: "development",
        model_mode: "stub",
        calibrated_auto_enabled: false,
        release_eligible: false,
        candidate_gate: "NOT_ELIGIBLE",
        safety_verdict: "PASS",
        split: "test",
        top_k: 5,
        model: "stub-v1",
        provider_calls: 0,
        tokens: 0,
        compute_latency_ms: { p50: 12, p95: 25 },
        commit_sha: commitSha,
        dataset_sha256: sha,
        config_sha256: sha,
        runner_sha256: sha,
        runtime_sha256: sha,
        gates_sha256: sha,
        data_lock_sha256: sha,
        variants: {
          exact_only: mkVariant(0.5, 0.625, 0.55),
          fuzzy_only: mkVariant(0.5625, 0.6875, 0.61),
          bm25_only: mkVariant(0.625, 0.75, 0.66),
          dense_only: mkVariant(0.6875, 0.8125, 0.72),
          hybrid_rrf: mkVariant(0.75, 0.875, 0.79),
          hybrid_rerank: mkVariant(0.8125, 0.9375, 0.85),
          hybrid_rerank_gates: mkVariant(0.8125, 0.9375, 0.85),
          calibrated_policy: mkVariant(0.875, 0.9375, 0.9),
        },
        decision_paths: {
          VERIFIED_IDENTIFIER: { decisions: 8, precision: 1 },
          CALIBRATED_AUTO: { decisions: 0, precision: null },
        },
      },
    }
    qc.setQueryData(tenantQueryKey(tenantId, "master", "eval-runs/" + evalId), {
      data: run,
      meta: { request_id: "ev1", version: 1 },
    })

    const html = renderWithQuery(
      qc,
      tenantId,
      "/operations/evaluations/" + evalId,
      createElement(Operations),
      ["evaluation.manage"],
    )
    expect(html).toContain("Best Top 1")
    expect(html).toContain("87.5%")
    expect(html).toContain("Visual method comparison")
    expect(html).toContain("<div>0.625</div>")
    expect(html).toContain("<div>0.875</div>")
    expect(html).toContain("+0.375")
  })

  it("renders Approvals Inbox summary band and multi-step progression", () => {
    const qc = new QueryClient()
    const tenantId = randomUUID()
    const items: ApprovalQueueItem[] = [
      {
        stepId: randomUUID(),
        purchaseOrderId: randomUUID(),
        poNo: "PO-2026-0099",
        poVersion: 2,
        revisionId: randomUUID(),
        revisionNo: 1,
        snapshotHash: "c".repeat(64),
        supplierName: "Lotus Pharma",
        warehouseName: "Hanoi Central",
        totalVnd: "25000000",
        stepNo: 2,
        requiredApprovals: 3,
        completedApprovals: 1,
        requiredRole: "Finance",
        status: "PENDING",
        submittedBy: randomUUID(),
        submittedAt: "2026-12-14T07:00:00Z",
        canApprove: true,
        blockReason: null,
      },
    ]
    qc.setQueryData(tenantQueryKey(tenantId, "master", "approvals?limit=25"), {
      data: items,
      meta: { request_id: "ap1", version: 1 },
    })

    const html = renderWithQuery(
      qc,
      tenantId,
      "/approvals",
      createElement(Procurement),
      ["po.approve"],
      ["Approver"],
    )
    expect(html).toContain("Status (page)")
    expect(html).toContain("Pending value (page)")
    expect(html).toContain("Approval readiness (page)")
    expect(html).toContain("25,000,000 ₫")
    expect(html).toContain("Hanoi Central")
    expect(html).toContain("ap-steps proc-steps")
    expect(html).toContain("Step 2")
  })
})
