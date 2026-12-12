# WP01 implementation instructions

13 December 2026 | [Readiness review](./10-plan-recheck.md) | [WP01 scope and ownership](./03-work-packages-execution-roadmap.md#L149-L198)

**Build the warehouse flow first.** A seeded user signs in through Keycloak, selects an organization and edits one warehouse through the Next.js BFF and Go Core. The same session cannot edit another tenant's warehouse. A second administrator revokes access and the next edit is denied. Database, browser and audit records must agree.

## Prompt for the next coding session

```text
Use docs/plan/11-wp01-implementation-instructions.md as the execution checklist.
Read docs/spec (5).md, docs/design (2).md and the WP01 section of plan 03.
Preserve the existing edits and all four original inputs. Begin with Stage 0.
Reproduce the review findings that affect the first package, fix the smallest
shared cause and repeat Loop A. Record remaining release blockers honestly.
Once the entry checks pass, implement WP01 only, in the order below.
Write a failing behavior test before each change. Use real local infrastructure
for identity, isolation, audit and concurrency. Keep model calls in stub mode.
Produce the WP01 evidence bundle and list every failed or pending test.
Stop before WP02 and WP03. Leave publishing, branch policy changes, deployment
and release tags to an explicitly authorized step.
```

## Stage 0 | Prepare the baseline

1. Inspect `git status --short --branch`, `git diff`, `git diff --cached` and `git rev-parse HEAD`. At review time the revised baseline was uncommitted. Both `scripts/ci/release_gate.py` and `scripts/ci/original-inputs.sha256` were untracked. Include both in the reviewed baseline. A worktree created from the old HEAD alone would omit the fixes. Preserve unrelated edits and keep the baseline separate from application work.
2. Read the [implementation requirements](../spec%20(5).md#L1856-L1863) and [design contract](../design%20(2).md). Use the spec for behavior and API decisions. Use the design for visual tokens, layout and interactions. Adopt the [short root instructions](./02-poteto-agentic-architecture.md#L280-L328) for the commands and features that actually exist.
3. Check the local tools below. During this review Python 3.12 with PyYAML 6.0.2 and Node 22 were present. The shell exposed pnpm 11 while [CI requests pnpm 9](../../.github/workflows/ci.yml#L349-L367). Go and Make were absent from PATH and the Docker engine was unreachable. Use a working Docker/Compose environment, a compatible Go toolchain, GNU Make, uv and the same pnpm version locally and in CI. Record exact versions in ADR-0002.
4. On Windows, preserve LF for the three Markdown originals and binary bytes for the JPEG. Use a short worktree path. A per-command Git setting of `-c core.autocrlf=false -c core.longpaths=true` during a fresh checkout preserved all four hashes. Add and test repository attributes for a durable fix. Never regenerate the approved hashes to hide a checkout difference.

```powershell
py -3.12 -c "import yaml; print(yaml.__version__)"
node --version
pnpm --version
go version
uv --version
make --version
docker compose version
docker info
py -3.12 scripts/ci/verify_plan_and_cicd.py --repo-root .
py -3.12 scripts/ci/release_gate.py self-test
py -3.12 scripts/ci/preflight.py
py -3.12 scripts/ci/preflight.py --strict-release
```

**Check the exit codes.** Before application code, the validator should pass seven gates, the release self-test should pass the 12 existing cases and normal preflight should exit 0. Strict release should exit 1 with missing prerequisites. Inspect the reason. A crash or activation error is a failure.

### Close the planning loop

- Align the warehouse test in plan 04 with Stage 3 below. Correct the early journey commands and full-suite timing in [R2](./10-plan-recheck.md). Record the strict lease boundary for WP03. Update the review status in plan 08 without discarding earlier evidence.
- In the planning and CI change, test partial, smoke and full capability discovery. Keep all draft `run_*` flags false and compare capability flags to the same tree's normal discovery. Add regression tests for a deleted runner with helpers present, a missing manifest with eight cards, a named partial journey, duplicate checksum entries and a fresh checkout.
- Track R4 through R7 separately as deployment blockers with owners and tests. Keep evaluation certification and promotion closed until those checks pass. Never count a pending control as a successful test. Rerun [Loop A](./05-verification-and-recheck-loop.md#L48-L55) and record the revision, commands, exit codes, independent review and explicit disposition of every open item. Resolve any blocking findings before advancing.

### Before opening the WP01 pull request

Obtain a successful hosted `ci-verdict` and security job on the revised planning baseline. Verify the [applicable main branch rules](./06-cicd-and-devops-blueprint.md#L172-L183). Record the run URL and tested SHA. Start the isolated foundation branch from the reviewed baseline and keep WP01 serial until merged.

These read-only commands assume the reviewed planning baseline has reached main. Compare the returned SHA with the intended baseline and inspect the corresponding jobs. If main still points to the old revision, keep the hosted check pending.

```powershell
$baseline = gh api repos/qwan30/pharmamatch-ai/branches/main --jq .commit.sha
gh run list --repo qwan30/pharmamatch-ai --workflow ci.yml --commit $baseline --json headSha,conclusion,url
gh api repos/qwan30/pharmamatch-ai/rules/branches/main
```

## Stage 1 | Freeze contracts and tests

- Create the requirement-to-test checklist in `docs/release-checklist.md`. Start the decisions for service boundaries, pinned dependencies and tenant authorization in ADR-0001, ADR-0002 and ADR-0009. Include foundation test files, the verification lockfile and the checklist in the WP01 ownership list.
- Define the three OpenAPI 3.1 contracts and generate the Go, TypeScript and Python clients under `contracts/generated/`. Cover every [WP01 method and path](./03-work-packages-execution-roadmap.md#L156-L164), including settings, membership, policies, audit and health. Specify authorization, errors, request ID, trace propagation, idempotency and [ETag rules](../spec%20(5).md#L1166-L1168). Keep future domain operations out of the active API.
- Design migration 0001 for `organizations`, `users`, `memberships`, `warehouses`, `approval_policies`, `idempotency_keys` and `audit_events`. Write the Stage 3 tests first. Show a meaningful failing assertion before making each behavior pass.

## Stage 2 | Build the smallest complete flow, then finish WP01

1. **Boot the stack.** Pin images and lockfiles. Supply `.env.example` with safe examples, ignored local secrets, `MODEL_MODE=stub` and `CALIBRATED_AUTO_ENABLED=false`. Bring up PostgreSQL 16, separate Redis broker and cache instances, Qdrant, MinIO, Keycloak, Go Core, a health-checked FastAPI service and Next.js. Keep synthetic accounts on loopback. Verify health and idempotent seed and migration commands.
2. **Implement the database boundary.** Separate global user and membership bootstrap queries from [tenant repositories](../spec%20(5).md#L174-L180). Use composite tenant references, forced row-level security, both read and write policies, and a non-owner, non-superuser [NOBYPASSRLS role](https://www.postgresql.org/docs/16/sql-createrole.html). Expose `*db.TenantTx` with private internals. After verifying membership, begin a transaction, run `SET LOCAL ROLE pharmamatch_app` and bind the tenant UUID as text with `SELECT set_config('app.current_tenant_id', $1, true)`. The [transaction-local setting](https://www.postgresql.org/docs/16/functions-admin.html#FUNCTIONS-ADMIN-SET) expires on commit or rollback. Test unset and empty settings.
3. **Implement sign-in and the warehouse flow.** Use OIDC authorization code with PKCE, server-side tokens, secure session cookies and CSRF/origin checks. Go verifies identity, membership and permissions on each request. Select through `POST /api/v1/organizations/:id/select`. Clear old tenant caches and requests on switch. Show active tenant and simulation status. Use real login, tenant selection and a minimal authenticated view. Leave the complete dashboard for WP10.
4. **Finish foundation behavior.** Complete all remaining WP01 operations, short-lived workload authentication, checked integer VND arithmetic, append-only redacted audit, idempotency and structured logs. Keep Go responsible for business writes. Add the Go, Python, web and schema [architecture checks](./02-poteto-agentic-architecture.md#L217-L231) to local lint and CI. Prove they reject invalid examples.

## Stage 3 | Acceptance tests that prove the cause

Seed a multi-organization Buyer for switching, an actor with explicit `org.manage` in A, a different A administrator with `member.manage`, and a B administrator. Use separate browser sessions. Give A and B one warehouse each with distinct IDs. Keep the one-row fixtures separate from the creation race.

| Test | Action | Proof required |
|---|---|---|
| AT-01, connection reuse | Pin one physical pgx connection under the restricted role. Query unset, in A, after commit, in B and after rollback. Use a new transaction for each observation and record the backend PID. | One PID and visible warehouse IDs `[], [whA], [], [whB], []`. A cross-tenant insert or update cannot persist. |
| AT-01, API | In A, list `GET /api/v1/warehouses`, then successfully `PATCH /api/v1/warehouses/:id` on A with current `If-Match`. Try B's existing ID and an unknown ID with otherwise valid requests. | Only A appears. Foreign and unknown IDs have indistinguishable public responses. The B administrator verifies unchanged data and version. The registry has no warehouse detail GET. |
| AT-40, switch slice | As the multi-org user, switch A to B and use Back. Inspect DOM, tenant-keyed queries and responses. | No A data flashes or survives in B. Keep full mobile and SSE coverage pending for WP10. |
| AT-36, revocation slice | With A explicitly active, prove the authorized actor can edit A. Have the second administrator revoke that membership. Repeat a valid edit from the original session with a fresh key and the new version. | First write succeeds. Next write is denied with 403 under the planned contract. Session and cache access are invalidated. No change to the warehouse. Verify the revocation and denial audit records. Test a Buyer without management rights separately. |
| AT-39, concurrent requests | Race two valid warehouse creation requests from independent connections with the same tenant, actor, route and key but different bodies. Replay the winning request with the same body. | One creation, one 409 and identical winning response on replay. One new warehouse and one successful creation audit event. A separate same-body race also produces one mutation. |
| INV-06 and INV-10 | Exercise overflow and rounding boundaries, stale or absent preconditions, unauthorized audit changes and a failed transaction. | Reject overflow, return 409 for stale and 428 for missing preconditions, prevent audit edits and preserve transactional consistency. |

## Stage 4 | Make local and hosted checks agree

- [Contracts CI](../../.github/workflows/ci.yml#L253-L263) calls `make test-contract` once both services appear. Run actual shared foundation schema and error-envelope tests now. Add [identity vectors](./03-work-packages-execution-roadmap.md#L204-L225) when owned and full Go/Python gate parity with matching. Empty Make recipes and empty test suites fail acceptance.
- [Integration CI](../../.github/workflows/ci.yml#L381-L407) currently starts one Redis instance. Use separate cache and broker services to match the [spec](../spec%20(5).md#L254-L255). Supply the required service configuration, restricted database role and object store setup to `make migrate`, `make test-integration` and `make test-security`. Ensure authentication tests have a real issuer.
- Provide the skill package, its pnpm lockfile, first feature card, verified runner and manifest. Enable only `auth-and-tenant-isolation`, map it to `wp01-foundation` and set `full_ready=false`. The named command and `--enabled` must execute the same assertions. Use the explicit skill directory below or provide a tested root forwarding script. Always write evidence relative to the repository root.
- Run the foundation journey in PR CI with Playwright and accessibility checks. Verify that OSV and Trivy actually scan the new lockfiles. Run a fresh migration and rollback or documented recovery test. Keep the existing required `ci-verdict` aggregator.

### Run from the repository root after implementation

```bash
set -euo pipefail
make bootstrap
make up
trap 'make down' EXIT
make migrate
make seed
make lint
make generate
git diff --exit-code HEAD -- contracts/generated/
test -z "$(git ls-files --others --exclude-standard -- contracts/generated/)"
make test
make test-contract
make test-integration
make test-security
pnpm --dir .agents/skills/verify-pharmamatch verify auth-and-tenant-isolation --scope wp01-foundation
pnpm --dir .agents/skills/verify-pharmamatch verify --enabled
python scripts/ci/verify_plan_and_cicd.py --repo-root .
```

Run the generation drift check against a clean candidate containing the generated clients. Bootstrap must install the pinned verification dependencies and Chromium for the local runner.

## Exit criteria

- Save the [required evidence](./03-work-packages-execution-roadmap.md#L196-L198) under `artifacts/wp01/` and `artifacts/verify/auth-and-tenant-isolation/`. Include health, migration, RLS, revocation, idempotency, lint, contract and browser results. Redact credentials, session cookies and signed URLs. Report the tested SHA, environment and exact commands.
- Record each deferred assertion in both `docs/release-checklist.md` and `test-results.json` with its scenario ID, scope, status `pending_wp`, owner and first runnable package. Keep document, SKU, purchase and object/vector checks, open task/proposal revocation and complete AT-40 visible until verified. The foundation slice can pass while its wider scenario stays pending.
- Require independent verification and a green hosted run for the WP01 change itself. Report any missing evidence as blocked. Only after the [package merge gate](./03-work-packages-execution-roadmap.md#L726-L735) is met and WP01 lands on main can WP02 and WP03 start.
