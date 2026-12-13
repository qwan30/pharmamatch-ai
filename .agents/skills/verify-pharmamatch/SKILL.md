---
name: verify-pharmamatch
description: Run local sign-in, tenant, catalog, Qdrant index, document quarantine, extraction, hybrid matching, and durable job checks through WP05 and inspect evidence.
---

Run `make bootstrap`, `make up`, `make migrate`, and `make seed` in the repository root. Use synthetic local data only. Run `pnpm --dir .agents/skills/verify-pharmamatch verify --enabled`. A named run uses the same manifest scopes. Check the [foundation card](features/01-auth-and-tenant-isolation.md), [catalog card](features/02-catalog-and-indexing.md), and [document ingestion card](features/03-document-ingestion-ocr.md) and confirm all evidence bundles under `artifacts/verify/`. Never approve a release with pending checks.
