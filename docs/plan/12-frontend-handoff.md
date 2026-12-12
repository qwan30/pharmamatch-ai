# Frontend handoff

13 December 2026 | [Run the web app](../../apps/web/README.md) | [Design references](../design/references.md) | [WP01 instructions](./11-wp01-implementation-instructions.md)

**Ready for local UI review.** The [approval queue](http://127.0.0.1:3000/approvals) opens in Vietnamese. Choose **EN** to switch languages. A fresh browser profile starts a separate synthetic workspace. Use [sign in](http://127.0.0.1:3000/login) to test one role at a time.

**Full release remains on hold.** The Next.js demo stores simulated work in local SQLite. It runs on loopback in development or with explicit opt-in for a compiled build. Use synthetic files only. The separate OIDC mode currently covers sign-in, organization selection and warehouses. None of the local results certify the real-stack acceptance tests in [plan 04](./04-ui-ux-design-and-feature-map.md).

## First walkthrough

Follow [Try one purchase](../../apps/web/README.md#try-one-purchase) in a fresh session. Minh turns DOC-1002 into a request and sources 20 packs. The expected order total is 1,995,000 ₫. Lan independently approves it and simulates dispatch. Nam records the lot, Mai reconciles and accepts the invoice, and Minh closes the order. Duy can find the order in the audit history. The [browser test](../../apps/web/tests/lifecycle.spec.ts) repeats this flow and checks that the closed state survives a reload.

## Scope by journey

| Journey in plan 04 | What you can try now | What still needs services or release evidence |
|---|---|---|
| 01 Identity and tenant isolation | Switch profiles and organizations, invite a member, edit warehouses, test denied actions | Keycloak, Go Core, PostgreSQL isolation, shared server sessions and real revocation evidence |
| 02 Catalog and indexing | Inspect SKU revisions, import and validate a batch, compare supplier offers | Persistent search indexing, vector retrieval and rebuild verification |
| 03 Document ingestion | Upload a [CSV quote](../../apps/web/examples/quote.csv) or a bounded single-sheet XLSX file, check duplicates and retry jobs | Signed file storage, scanning, PDF and image processing, OCR workers |
| 04 Entity resolution | Inspect row evidence and candidate conflicts, claim a review and resolve it | Real extraction evidence, model calibration and concurrent worker tests |
| 05 Procurement and approvals | Allocate offers, submit an order, reject self-approval and inspect decisions | Core pricing and policy enforcement, transactional revisions and concurrency tests |
| 06 Receiving and inventory | Post a receipt, inspect lots and movements, request adjustments and returns | Database-backed stock ledger and concurrent posting tests |
| 07 Invoice reconciliation | Compare order, receipt and invoice, correct a variance and link a return credit | Multi-line invoice integration and durable accounting checks. The demo drafts one SKU at a time and makes no payment. |
| 08 Copilot and operations | Confirm a proposed draft, run a small rule-based evaluation, inspect jobs and download CSV reports | Provider streaming, frozen evaluation data, measured release gates and signed asynchronous exports |

## Local verification

The [reproduction commands](../../apps/web/README.md#checks) run from `apps/web`. The frozen install, lint, type check, generated workspace types comparison and production build passed locally.

- **79 unit and integration tests passed.** The separate compiled identity run passed five checks, including four already counted in the default suite. Its temporary issuer and Core fixture exercise the browser adapter.
- **33 Chrome tests passed.** The [layout suite](../../apps/web/tests/layout.spec.ts) covered 40 page examples in Vietnamese and English at 375, 768, 1024, 1280, 1440 and 1920 pixels. Automated axe checks passed for 15 pages in both languages at 375 and 1440 pixels. Manual screen-reader review remains open.
- [Visual checks](../../apps/web/tests/visual/screens.spec.ts) compared consecutive captures. Inspect the local files in `artifacts/frontend/screens/vi` and `artifacts/frontend/screens/en`. They have no approved reference baseline yet. Logs and captures are local build outputs.

## Next implementation step

1. Follow [Stage 0](./11-wp01-implementation-instructions.md#stage-0--prepare-the-baseline) and carry forward the [open findings](./10-plan-recheck.md). Preserve this frontend and the revised CI files when preparing the baseline. Use the pinned pnpm version from the web app.
2. Freeze the Core contract. Reconcile the [proposed adapter fields](../../apps/web/api/identity.md#proposed-core-wire-contract) with it and generate the shared clients. The [local workspace API](../../apps/web/api/openapi.yaml) describes the browser interface only.
3. Run the warehouse journey against Keycloak, Go Core and PostgreSQL with simulation disabled. Prove that tenant switching, stale revisions, duplicate writes and revoked access produce the expected database and audit results. Keep the local browser suite for UI regressions.
4. Collect the WP01 evidence and hosted CI verdict before advancing through the [roadmap](./03-work-packages-execution-roadmap.md). Keep the full-stack verification manifest and deployment gates closed until their real prerequisites pass.
