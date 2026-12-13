---
name: verify-pharmamatch
description: Run local sign-in, tenant, catalog, supplier, offer and import checks through WP02 and inspect evidence.
---

Run `make bootstrap`, `make up`, `make migrate`, and `make seed` in the repository root. Use synthetic local data only. Run `pnpm --dir .agents/skills/verify-pharmamatch verify --enabled`. A named run uses the same manifest scopes. Check the [foundation card](features/01-auth-and-tenant-isolation.md) and [catalog card](features/02-catalog-and-indexing.md) and confirm both evidence bundles under `artifacts/verify/`. Never approve a release with pending checks.
