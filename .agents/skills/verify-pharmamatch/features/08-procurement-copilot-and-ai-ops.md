# Procurement Copilot and AI operations

Run `pnpm --dir .agents/skills/verify-pharmamatch verify procurement-copilot-and-ai-ops` against the seeded local stack. Pass `--locale en` for English. The default locale is Vietnamese.

## Scope

The `wp10-copilot-reports` scope exercises synthetic records only.

- Run the Copilot and export integration suites. Check ownership, SSE replay, ambiguous products, refused actions, concurrent confirmation, stale offers, revoked buyer access, worker restrictions and formula handling in both CSV and XLSX.
- Sign in with OIDC. Filter the procurement report to one simulated draft, carry the filters to the export form and download that specific CSV. Check its simulation banner, escaped supplier name, order state and total in VND.
- Create a conversation about the exported SKU, inspect its product citation, ask for a forbidden action and follow the original citation to the catalog.
- Resume a completed turn from event 1, reconnect with the last event ID and reject duplicate events. Simulate a stream outage using HTTP 204 and verify a live poll recovers the answer. The first running snapshot is replayed to make the outage reproducible.
- Verify a missing stock balance stays unknown, then preview and explicitly confirm a synthetic draft at 375 pixels. Check its amount and draft state.
- Check horizontal overflow and automated WCAG A/AA rules on Copilot and exports at 375 and 1920 pixels. Check forced RLS on the four Copilot tables and the export table. Verify every unexpired successful export has an object key and digest.

## Evidence

Read `artifacts/verify/procurement-copilot-and-ai-ops/test-results.json` for the run status and outstanding scenarios. The same directory contains `api-tests.xml`, `api-response.json`, `db-invariants.json`, `browser.json` and screenshots. Request logs omit query strings, download credentials and payloads.

Set `PM_VERIFY_COMPARISON` to the path of a checksummed development comparison manifest to verify all eight methods against the overall, Vietnamese and hard-negative slices in the administrator view. CI generates a fresh comparison. Full scope requires this variable. This also scans the evaluation page at both widths. The five-minute server expiry checks run separately in `make test-security`. Release verification still requires sealed evaluation evidence and manual accessibility checks.
