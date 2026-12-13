# WP02 local catalog handoff

Open [the connected app](http://127.0.0.1:3180/login) using the numeric host. Choose SSO, sign in as `admin` with the synthetic `PM_USER_PASSWORD` in the ignored root `.env.wp01`, then select Hanoi. The [WP01 guide](./13-wp01-handoff.md) lists accounts, ports and prerequisites. The [standalone walkthrough](./12-frontend-handoff.md) has a separate data store.

## Try the connected workflow

1. In [Products & SKUs](http://127.0.0.1:3180/catalog), create a synthetic SKU. Try `ING-A`, `ING-B`, `SYN-MFR-01` and a box containing 10 blisters of 10 tablets each. Give it a unique verified test identifier. Reuse the identifier on a second SKU to see the conflict. Edit the first SKU, then open revision 1.
2. Propose an alias. In a separate browser profile, sign in as `manager` for the same organization to approve or revoke it. Supplier mapping verification also requires a different person from the proposer. A changed identity requires fresh review.
3. Add a [supplier](http://127.0.0.1:3180/suppliers), map a supplier code and enter an [offer](http://127.0.0.1:3180/offers) for an active SKU. Compare 20 packs at 95,000 VND each, 500 basis points tax and zero discount and shipping. The expected total is **1,995,000 VND**. The `buyer` account can read the catalog and work with suppliers and offers. All comparisons are previews. No orders or payments leave the app.
4. In the catalog, download the import template. Use UTF-8 CSV or a single-sheet XLSX, up to 2 MiB and 5,000 data rows. Keep the 13 column names and order. The final three columns contain JSON for components, pack and identifiers. The local verifier writes a mixed example to `artifacts/wp02/mixed.xlsx`. Change the example codes before reuse because the browser test commits its valid rows.
5. Preview, select eligible rows and set the first chunk size to one. Confirm, reload the import URL and resume. The batch keeps its original selection. Invalid rows stay excluded. Download a CSV using search and status filters. An export expires and belongs to the requesting account and organization.

## Reproduce local verification

Start Docker Desktop with Linux containers. Run these commands in PowerShell from the repository root. Use the same order with `make` on Linux. Run connected suites serially because the foundation checks revoke and restore a test membership.

```powershell
./scripts/wp01/dev.ps1 bootstrap up migrate seed health
./scripts/wp01/dev.ps1 generate lint test test-contract
./scripts/wp01/dev.ps1 test-integration test-security test-e2e
corepack pnpm@9.15.9 --dir .agents/skills/verify-pharmamatch verify catalog-and-indexing --scope wp02-catalog --locale en
```

The enabled journeys default to Vietnamese. Each run replaces the latest journey output. Save a copy before switching languages. Use `./scripts/wp01/dev.ps1 down` to stop the stack while retaining the database volume. Keep the corresponding local credentials.

| Check | Local evidence |
|---|---|
| AT-02, SKU revision, two components, two pack levels, duplicate identifier and archive | `artifacts/wp02/at02-sku-revision-collision.log` |
| AT-03, preview, rejected rows, partial commit, replay and resume | `artifacts/wp02/at03-bulk-import-resume.log` |
| AT-16, offer eligibility, stale revisions, split preview and integer VND | `artifacts/wp02/api-response.json` and `artifacts/wp02/integrated.log` |
| AT-35, CSV formula escaping and authorized retrieval | `artifacts/wp02/catalog-export-formula-check.log` |
| Connected browser, API, SQL, accessibility and screenshots | `artifacts/verify/catalog-and-indexing/` and `artifacts/verify/auth-and-tenant-isolation/` |

## Boundaries and next stage

The authenticated Next.js routes forward tenant-scoped requests to Go Core. PostgreSQL stores revisions, upload evidence, committed rows and catalog events. Search uses exact matches and PostgreSQL trigrams. The [identity decision](../adr/0004-catalog-identity.md) covers retries, direct authenticated uploads and local asynchronous export recovery. The [VND decision](../adr/0012-money-and-simulation.md) explains rounding and split comparison limits. Supplier and offer selectors currently load directory pages eagerly. Check large catalogs before rollout.

Keep hosted checks, merge and deployment pending. The [release checklist](../release-checklist.md) tracks deferred scenarios, including WP05 indexing and WP07 purchase order history. Use synthetic data, stub models and disabled calibrated decisions.

### WP03 instructions

Start a separate local worktree from the verified local WP02 revision. Follow [the WP03 roadmap](./03-work-packages-execution-roadmap.md#wp03-durable-job-ledger-transactional-outbox-quarantine-storage--worker-bridge) and its file boundaries. Preserve migration 0002, the catalog contracts and the WP01 and WP02 regression checks.

1. Lock the internal task and job OpenAPI contracts, regenerate clients and check for drift. Model the job lease, fencing and outbox protocol before implementation.
2. Add migration 0003, atomic jobs and outbox writes, the Go dispatcher and reconciler, the Celery bridge, quarantine and the isolated scan worker. Connect tenant-scoped job status and events to the operations UI.
3. Run AT-06, AT-31 and AT-32 on isolated local fixtures, including worker interruption, broker loss and stale or expired leases. Save model-check results, failure and recovery logs and the jobs UI screenshot under `artifacts/wp03/`. Repeat both existing journeys and obtain independent verification. Keep publishing and deployment outside this step.
