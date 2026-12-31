# WP09 Handoff: Bounded AI Procurement Copilot


> Evidence note: Missing historical run artifacts are marked explicitly below. Historical measurements are not re-certified by the current audit.

Branch: `feat/full-release-wp03-wp12`
Base checkpoint commit: `4e60581` (with post-`4465bbd` test and pagination updates in working tree)
ADR: [0005-copilot-bounded-tool-execution.md](../adr/0005-copilot-bounded-tool-execution.md)

## Delivered Scope
- **Contracts (`contracts/openapi/{core,ai,internal}.yaml`, `contracts/schemas/tools/`):**
  - Thread, turn, SSE replay (`/copilot/threads`, `/copilot/threads/{threadId}/messages`, `/turns/{turnId}/events`), and human confirmation endpoints (`/copilot/proposals/{proposalId}/confirm`, `/reject`).
  - Typed tool schemas for 10 allowlisted operations (`search_catalog`, `get_sku`, `get_inventory`, `compare_offers`, `get_document_status`, `list_review_tasks`, `get_purchase_status`, `get_invoice_exceptions`, `preview_purchase_draft`, `propose_purchase_draft`).
- **Database, TLA+, & Go Core (`db/migrations/0009_copilot.sql`, `formal/tla/CopilotActionProposal.tla`, `services/core/internal/copilot/`, `services/core/internal/procurement/copilot.go`):**
  - 4 `FORCE ROW LEVEL SECURITY` tables (`copilot_threads`, `copilot_messages`, `copilot_tool_runs`, `action_proposals`) enforcing `<= 45s` turn deadlines, `0..6` tool calls per turn, `0..2` in-flight tools, `<= 5m` proposal TTL, `(state = 'CONSUMED') = (purchase_order_id IS NOT NULL)`, and exact 10-tool allowlist.
  - Short-lived HMAC-SHA256 `TurnGrant` (`<= 45s`, no OIDC token, no direct AI DB access), live `CheckMember` RBAC recheck per tool execution, atomic reservation/restoration on linked purchase requests, `409 PROPOSAL_STALE` when underlying offer/SKU state changes, and atomic `DRAFT`-only PO creation upon explicit confirmation.
- **Python AI Copilot & Web UI (`services/ai/pharmamatch/copilot/graph.py`, `services/ai/app/routers/copilot.py`, `apps/web/components/copilot/`):**
  - Bounded LangGraph workflow (`recursion_limit: 4`) supporting bilingual VI/EN queries, `BOUNDARY` refusal for prohibited prompt injections (`sql`, `change role`, `approve`, `dispatch`, `pay`, `dosage advice`), `CLARIFY` ambiguity prompts, and SSE reconnect/polling fallback in `/copilot`.

## Measured Verification Evidence
- `lint` & `test` (same-rev-quality.log (artifact unavailable in the current checkout)): `go test -race` PASS (`internal/copilot`), AI `pytest` `94 passed`, Web Vitest `105 passed` (including `copilot-stream.test.ts` `2/2`).
- `test_wp09_copilot.py` (same-rev-integration.log (artifact unavailable in the current checkout)): `6/6` PASS (`AT-28`, `AT-29`, `AT-30`, `AT-36` claim + proposal revocation, `AT-39` concurrent confirm idempotency, linked draft reserve/cancel, and all 10 tools + `Approver` draft denial in [live-copilot-ten-tools.log](../../artifacts/wp09/live-copilot-ten-tools.log)).
- `test-security` (same-rev-security.log (artifact unavailable in the current checkout), live-expiry.log (artifact unavailable in the current checkout)): `test_wp09_wp10_expiry.py` PASS enforcing server TTL expiration.
- TLA+ (tlc-copilot-action-proposal.log (artifact unavailable in the current checkout)): TLC checked `220` states (`72` distinct, depth `9`, `0` errors).
- `verify-pharmamatch` ([procurement-copilot-and-ai-ops](../../artifacts/verify/procurement-copilot-and-ai-ops/test-results.json)): `status: "passed"`, `0` axe-core violations, `0` console errors across VI and EN runs.
- Independent review artifact is unavailable in the current checkout, so no current PASS claim is made. See [OPEN_BLOCKERS.md](../../artifacts/productionization/OPEN_BLOCKERS.md).

## Pending Scope
- `MODEL_MODE=stub` handles deterministic routing locally; real LLM provider verification (`Copilot p95 time to first token` metric & `AT-38` held-out Copilot slice) requires external provider credentials and human-labeled evaluation fixtures.
