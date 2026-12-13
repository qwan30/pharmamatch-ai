---
name: verify-pharmamatch
description: Run local sign-in, tenant, catalog, Qdrant index, document quarantine, extraction, hybrid matching, HITL review center, procurement/sourcing/approvals/simulated dispatch, receiving/inventory/3-way invoice reconciliation, and durable job checks through WP08 and inspect evidence.
---

Run `make bootstrap`, `make up`, `make migrate`, and `make seed` in the repository root. Use synthetic local data only. Run `pnpm --dir .agents/skills/verify-pharmamatch verify --enabled`. A named run uses the same manifest scopes. Check the [foundation card](features/01-auth-and-tenant-isolation.md), [catalog card](features/02-catalog-and-indexing.md), [document ingestion card](features/03-document-ingestion-ocr.md), [review center card](features/04-entity-resolution-review.md), [procurement card](features/05-procurement-sourcing-approvals.md), [receiving & inventory card](features/06-receiving-lots-inventory.md), and [3-way invoice reconciliation card](features/07-three-way-invoice-reconcile.md) and confirm all evidence bundles under `artifacts/verify/`. Never approve a release with pending checks.
