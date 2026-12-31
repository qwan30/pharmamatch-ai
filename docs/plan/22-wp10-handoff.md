# WP10 Handoff: Complete Frontend, Operational Reporting, Exports, i18n, and Accessibility


> Evidence note: Missing historical run artifacts are marked explicitly below. Historical measurements are not re-certified by the current audit.

Branch: `feat/full-release-wp03-wp12`
Base commit: `4465bbd` (with post-`4465bbd` audit timeline & UI test updates in working tree)
ADRs: [0009-tenant-authorization.md](../adr/0009-tenant-authorization.md), [0012-money-and-simulation.md](../adr/0012-money-and-simulation.md)

## Delivered Scope
- **Database & Go Core (`db/migrations/0010_reporting_exports.sql`, `db/migrations/0013_audit_timeline.sql`, `services/core/internal/reporting/`, `services/core/cmd/api/report_download.go`):**
  - `report_exports` with `FORCE ROW LEVEL SECURITY`, composite tenant/actor FK `(tenant_id, actor_id) -> memberships(tenant_id, user_id)`, strict object-key prefix check, and `0013_audit_timeline.sql` index on `audit_events(tenant_id, created_at DESC, id DESC)`.
  - Actor-fenced export listing/retrieval (`ActorID: req.Actor`), `OpReportDownload` capability tokens (`<= 5m` TTL), SHA-256 verification before byte streaming, `RecordAudit` on issuance, and spreadsheet formula escaping across CSV and XLSX exports (`AT-35`).
- **Connected Frontend (`apps/web/components/{client,nav,operations/*,reporting/*,copilot/*}.tsx`):**
  - Connected `/dashboard`, `/reports`, `/reports/procurement`, `/reports/ai-quality`, `/exports`, `/audit`, `/operations/evaluations`, `/operations/jobs`, and `/copilot` inside `<Shell>` with tenant-scoped query keys (`web_token_guard.mjs`).
  - SSE `Last-Event-ID` reconnect & polling fallback on connection loss, cache/SSE cleanup on org switch or Back navigation (`AT-40`), responsive mobile layout checks (`375px`), and bilingual VI/EN localization.

## Measured Verification Evidence
- `lint` & `test` (same-rev-quality.log (artifact unavailable in the current checkout)): `eslint` (0 warnings), `stylelint`, `web_token_guard.mjs`, `web_index_guard.mjs`, `tsc --noEmit`, and Vitest `19 passed (105 tests)`.
- Integration & Expiry Security (same-rev-integration.log (artifact unavailable in the current checkout), live-exports.log (artifact unavailable in the current checkout), live-expiry.log (artifact unavailable in the current checkout)): `test_wp10_exports.py` `2/2` PASS (`CSV` & `XLSX` fencing, isolation, formula neutralization) and `test_wp09_wp10_expiry.py` PASS (`307.44s`).
- Bilingual Playwright + Automated Accessibility (same-rev-e2e-vi.log (artifact unavailable in the current checkout), same-rev-e2e-en.log (artifact unavailable in the current checkout)):
  - All 8 `verify-pharmamatch` journeys in `vi` and `procurement-copilot-and-ai-ops` in `en` show `"status": "passed"`, `0` `consoleErrors`, and `0` axe-core WCAG 2.2 AA violations across desktop and `375px` mobile viewports (`artifacts/verify/*/test-results.json`).
- Independent review artifact is unavailable in the current checkout, so no current PASS claim is made. See [OPEN_BLOCKERS.md](../../artifacts/productionization/OPEN_BLOCKERS.md).

## Pending Scope
- Automated `axe-core` checks pass (`0` violations), while a manual WCAG 2.2 AA screen-reader and assistive-technology review remains an external/human gate.
- `verify-pharmamatch/manifest.json` stays at `full_ready: false` while `AT-38` remains pending.
