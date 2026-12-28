# P2-P5 | From quote evidence to local integration

## Scope and baseline

Preserve the existing buyer workflow in [25](25-buyer-sourcing.md) and trace in [27](27-ai-observability.md). Frozen input inventory in artifacts/verify/p2-p5/baseline.json covers 112 changed paths and 120 API paths. The report lines 118-162 define local outcomes. Synthetic data only, MODEL_MODE=stub and calibrated decisions disabled. No external connections, order transmission, posting, payments, deployments or new services. Keep AT-38 and real comparative studies pending.

## P2 | Buyer decisions

Extend the budgeted request preview. Preserve request order, MOQ, accepted quote revision, shared capacity, fixed discount, half-up tax, freight, exact pack, unexpired available stock, integer VND cap and stale confirmation protection. Demand is net. Show coverage and prior commitments separately, flag duplicate requests, open orders, excess and comparable price deviations. Include historical approved price dates and sources by supplier and SKU/pack, lead terms, delivery record from actual receipts with denominator and unknowns. Separate lot expiry from quote validity. Never invent supplier product expiry. Recompute evidence on confirmation. Quantify simulated savings against an alternate feasible same-quantity basket using identical constraints, return unavailable for no matching comparator or missing data. Explain shortfalls, cost and evidence in both locales. Expose existing weekly multi-request analysis, scope by warehouse and VN week, verify limits and compare small cases to enumeration including missed packs. Keep weekly scope advisory. Test competing offers, shortages, stale evidence, unauthorized scope and actual draft totals.

## P3 | Business outcomes

Extend reports with a tenant and time scoped live panel from existing documents, review, jobs, match, usage and purchasing records. Distinguish elapsed lead from active time. Add an audited local study capture for identical case IDs across MANUAL, TRADITIONAL and AI_ASSISTED with measured active review, purchasing, checking and correction intervals, readiness, lead, valid outcome, rows matched/reviewed, discrepancies, rework and cost inputs. Confirm before recording. Core validates bounded integers, consented synthetic case IDs, time coherence, unique arm per case and actor permissions. Report completeness, denominators, comparable complete triplets, valid completions, failures, uncertainty, human rates and AI plus labor cost per valid record, including failed effort. No silent zero imputation or cross-currency sums. Test known values, missing and invalid cases, replay and tenant isolation. No real performance claim.

## P4 | Assisted planning

Wire the existing weekly tools and research graph to Copilot with a structured goal, warehouse, week, cap and request scope. Retrieve current evidence and inventory, compute in Core, independently verify, explain and show sources. Tie an actionable request plan to existing guarded draft confirmation. No agent grant to commit. Reject stale or altered inputs and require the buyer to explicitly confirm before draft creation and separate approval. Exercise D0 via Core, S1 and M1 via the existing graphs on matched frozen scopes. Record actual timings, costs when known, feasibility, violations, evidence, quality and shortfall against an independent oracle. Keep the full scheduled denominator, score errors and timeouts zero and mark drift or missing arms INCONCLUSIVE. Default D0, no automatic M1 promotion. Verify missing scope, denied actions, replay and adversarial evidence.

## P5 | Synthetic supplier portal and adapter

Add authenticated local supplier intake in the existing documents surface. Bind supplier identity to authorized tenant records, verify type and bytes through existing upload, finalize and worker path. Track external delivery ID, content digest and linked document with concurrency-safe deduplication. Route conflicting identities, ambiguous matches and duplicate conflicts to Review Center. Require reason, fresh version, permission and audit for decisions. Preserve failure and retry lineage. Implement a local pilot adapter for an eligible reconciled invoice with source version, validated integer totals, stable event identity, explicit human initiation, retryable simulated failure, local acknowledgment and replay without duplicate business effects. No network destination. Test parallel replay, foreign supplier, review resolution, recovery, adapter rejection and acknowledgment.

## Delivery gates

Each phase changes OpenAPI first, regenerates clients and sqlc, tests failures before implementation, adds EN/VI desktop and narrow browser journeys against the real local stack and checks API, DB, permissions, reload, errors and accessibility. Use Core TenantTx, forced RLS, composite references, fresh server roles, scoped idempotency, preconditions and audit. Keep tokens server-side and cache keys scoped. Review each phase independently, fix and repeat. Log decisions in artifacts/verify/p2-p5/decision.tsv. Final gates include make bootstrap, up, migrate, seed, generate twice with checksum comparison, lint, test, test-contract, test-integration, test-security, test-e2e, diff review and down. Roll out additive DB and Core before clients. Disable new entry points first on rollback and retain records. External supplier authentication, accounting certification, real model evaluation and release require separate authorization.

## Independent review amendments

* Match pack counts per request line and show signed comparator minus proposed VND, including losses. Use fastest lead as the alternative. Show any discrepancy between a weekly split and the fresh one-request calculation, including repeated revision, MOQ and freight. Weekly results never create orders. Only existing eligible single supplier, single warehouse, single request proposals with 1-20 unique SKUs, 1-100000 packs each and no repeated revision use Copilot confirmation. For multiple suppliers follow each request link, recalculate and explicitly accept current evidence in Buyer.
* Capture disjoint active seconds for review, procurement, checking and correction. Record AI wait separately. Use elapsed start to valid completion for end-to-end time including concurrent waits once. Count detected labeled discrepancies over known discrepancies, false positives separately, misses by subtraction. Synthetic labels only. Explicit denominators and methodology await field validation.
* Exercise the seven weekly protocol cases including exact cap, one VND over, missing scope, incomplete evidence, drift, insufficient authority, multi-supplier review, unapplied quotes and unsafe output. Freeze one identical local pass per case per arm with equal cap, snapshot, timeout and tool limits and record per-case results against an independent enumerator. Reserve protocol-scale repetitions for the external study. Keep research disabled by default, explicitly exercise enabled and disabled local configurations.
* Bind a local portal actor to a supplier on the server. Verify authorization for upload, finalize and retry. Lock delivery identity and server digest before queueing. Hold conflicts even when allowDuplicate is omitted. Test same ID different bytes, same bytes different ID, ambiguous identity and concurrent finalize with one pipeline after adjudication. No supplier can read another supplier's delivery.

## Local operator guide

1. In Purchase requests, choose a warehouse request and the verified landed-cost strategy. A preview shows the other open requests, outstanding orders, usable stock, units expiring within 30 days and up to five earlier applied quotes for the same supplier, revision and pack. Price change uses the most recent comparable quote. Clean receipts count posted receipts at that warehouse with accepted units and no rejected or quarantined units. This is an acceptance proxy. The quoted lead time remains a supplier term. Potential duplication is a warning. Stock never silently cancels demand. The fastest-first comparison is also greedy, so a negative value can occur. Identical allocations or different line quantities leave the comparison unavailable.
2. In Reports → AI quality, select a time range. Live cycle times use recorded timestamps. Use the impact form to record a timed synthetic observation after checking its labels. Record actual wall time once, including wait. Keep review, purchasing, verification and correction work disjoint. Use the same SYN case, row count and labeled discrepancy count in all three arms. Enter AI cost in VND for the study separately from live micro-USD estimates. Failed attempts contribute cost, and only valid completions form the cost denominator. The paired view is descriptive. A local replay cannot establish a business saving.
3. In Copilot create a conversation, choose weekly purchasing, a warehouse, Monday in Vietnam and budget. Choose D0 for normal local use. Recalculate an individual request to see changes before opening Buyer. A proposal needs an authorized human confirmation. An order stays in draft until normal approval. A changed snapshot requires another preview.
4. On the isolated synthetic stack sign in as portal1 or portal2. Submit the delivery ID, supplier code and file in Documents. Inspect held submissions in the internal Review Center. A unique mismatch requires human confirmation of the bound supplier. Reject unknown, ambiguous or duplicate submissions. Inspect a reconciled and accepted invoice, run the local pilot and examine its receipt. Simulate failure before retry to verify the same event is reused. No accounting endpoint is configured.

## Reproduce local checks

From the repo root with the isolated stack running, execute the following in PowerShell. Keep the local environment secrets in .env.wp01. Run one database journey at a time.

```powershell
$env:MODEL_MODE="stub"
$env:CALIBRATED_AUTO_ENABLED="false"
foreach ($lang in "en","vi") {
  $env:PM_BUYER_LOCALE=$lang
  uv run --frozen --project services/ai python -m pytest tests/integration/test_buyer_journey.py
  $invoice = (uv run --frozen --project services/ai python -m tests.integration.test_portal_pilot | Select-Object -Last 1)
  node --experimental-strip-types .agents/skills/verify-pharmamatch/scripts/portal-pilot.ts $invoice $lang
}
node --experimental-strip-types .agents/skills/verify-pharmamatch/scripts/p3-impact.ts
uv run --frozen --project services/ai python scripts/wp01/weekly_study.py
docker compose -p pmwp01 --env-file .env.wp01 -f compose.yaml -f compose.research.yaml up -d --wait --no-deps core ai dispatcher
$env:PM_TEST_RESEARCH_MODE="enabled"
$env:PM_WEEKLY_BROWSER="1"
uv run --frozen --project services/ai python -m pytest tests/integration/test_procurement_step3_copilot.py::test_step3_enabled_weekly_packet_wp09_rollback_and_inventory_stale_proposal
Remove-Item Env:PM_TEST_RESEARCH_MODE,Env:PM_WEEKLY_BROWSER
docker compose -p pmwp01 --env-file .env.wp01 up -d --wait --no-deps core ai dispatcher
```

Keep the default configuration for the standard gates. See the [release checklist](../release-checklist.md) for remaining external evidence. The local import table contains synthetic payloads and acknowledgments only.
