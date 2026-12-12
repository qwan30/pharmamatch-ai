---
name: verify-pharmamatch
description: Run real sign-in, warehouse and tenant checks against the local WP01 stack and inspect evidence.
---

Run `make bootstrap`, `make up`, `make migrate`, and `make seed` in the repository root. Use synthetic local data only. Run `pnpm --dir .agents/skills/verify-pharmamatch verify --enabled`. A named run uses the same manifest scopes. Check the [foundation card](features/01-auth-and-tenant-isolation.md) and confirm the evidence under `artifacts/verify/auth-and-tenant-isolation/`. Never approve a release with pending checks.
