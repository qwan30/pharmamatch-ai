# WP01 local foundation handoff

The connected app runs on [127.0.0.1:3180](http://127.0.0.1:3180/login). Use the numeric address because the OpenID Connect callback is registered for that host. The [standalone walkthrough](./12-frontend-handoff.md) remains available separately. Later purchasing, document and AI features in that walkthrough still use synthetic fixtures.

## Run locally

Start Docker Desktop with Linux containers. Use [the pinned toolchain](../adr/0002-dependency-matrix.md), a C compiler for the Go race detector and Python 3.12 with PyYAML for the plan checks. On this Windows machine the wrapper resolves the installed local development tools. Run these commands from the repository root.

```powershell
./scripts/wp01/dev.ps1 bootstrap up migrate seed health
```

On Linux use `make bootstrap up migrate seed health`. The Compose project is `pmwp01`. Web, Keycloak, Go, AI and PostgreSQL bind to loopback ports 3180, 8180, 8181, 8182 and 55431. The two Redis instances, Qdrant and MinIO use the private Docker network. Local startup creates an ignored `.env.wp01` with random secrets, imports a synthetic realm and provisions the local bucket. The database volume persists across `make down`. Keep its credentials with that volume.

Choose **Đăng nhập SSO** or **Sign in with SSO**. Use the shared synthetic password in the `PM_USER_PASSWORD` entry of the ignored root `.env.wp01` file. Do not include this file, the generated Keycloak realm, tokens or cookies in reports. Use separate browser profiles for simultaneous users.

| User | Access | Suggested check |
|---|---|---|
| `buyer` | Buyer in Hanoi and Saigon | Switch pharmacies, then go Back. Only the current warehouse should appear. |
| `manager` | Hanoi administrator with organization management | Edit the Hanoi warehouse and reload. |
| `admin` | Second Hanoi administrator | Manage members, policies and settings. Inspect audit history. |
| `south` | Saigon administrator | Check the Saigon warehouse independently. |
| `invite` | Registered synthetic identity | Add `invite@example.invalid` to a test organization. |

Use the seeded Hanoi and Saigon organizations for the one-warehouse isolation checks. Create a separate organization to try additional warehouses. Run connected tests serially. They update the test warehouse, revoke and restore the manager and create independent organizations for concurrent or administrative writes. Avoid editing fixtures during a test. The local recovery test creates and removes only its own disposable database.

## Reproduce verification

```powershell
./scripts/wp01/dev.ps1 lint generate test test-contract recovery test-integration test-security
./scripts/wp01/dev.ps1 test-e2e
py -3.12 scripts/ci/verify_plan_and_cicd.py --repo-root .
py -3.12 scripts/ci/preflight.py
py -3.12 scripts/ci/preflight.py --strict-release
```

The last command should report missing release prerequisites until the full evaluation, eight journeys and fault suite are ready. In a checkout of the foundation commit, verify generated code with both commands below. The second should print nothing.

```powershell
git diff --exit-code HEAD -- contracts/generated services/core/internal/platform/db/queries
git ls-files --others --exclude-standard -- contracts/generated services/core/internal/platform/db/queries
```

With the pinned Go and Python tools on PATH, the two forms of the verification command use the same assertions.

```powershell
corepack pnpm@9.15.9 --dir .agents/skills/verify-pharmamatch verify auth-and-tenant-isolation --scope wp01-foundation
corepack pnpm@9.15.9 --dir .agents/skills/verify-pharmamatch verify --enabled --locale en
```

Inspect `artifacts/wp01/` for health, migration recovery, restricted-role connection reuse, authorization, conflict, schema, lint and dependency evidence. Use `artifacts/verify/auth-and-tenant-isolation/` for the latest browser run, including `test-results.json`, screenshots, sanitized API responses and the database comparison. Each run records the checkout revision. For a reproducible review use the local foundation branch. A copy in a working tree with uncommitted changes reports that tree's HEAD.

## Boundaries and next steps

- The browser uses Keycloak authorization code and S256 PKCE. Only the isolated integration client supports direct grants for API fixtures. Tokens stay in one server process. Restarting it clears sessions. See [identity and session handling](../../apps/web/api/identity.md).
- Go owns the API and business transactions. Database checks cover the restricted role, forced row security, commit and rollback, audit immutability and conflicting writes. See [tenant authorization](../adr/0009-tenant-authorization.md) and the [Core contract](../../contracts/openapi/core.yaml).
- The whole frontend uses strict TypeScript. The additional indexed access check covers the WP01 identity, query, design, model, settings and client modules. The older simulation and its test suite still need wider indexed access cleanup.
- The AI service exposes health checks in stub mode. Calibrated automation stays off. No live orders, payments or provider calls are enabled. [The release checklist](../release-checklist.md) tracks deferred scenarios and owners.
- Hosted checks for the planning baseline and WP01 are pending by request. No push, pull request, branch rule change, merge or deployment is part of this local delivery. Before advancing, verify the hosted security checks and `ci-verdict` for both revisions, verify branch rules, obtain independent approval and merge WP01. Only then start [WP02 and WP03](./03-work-packages-execution-roadmap.md). R4 through R7 remain deployment blockers in [the planning review](./10-plan-recheck.md).
