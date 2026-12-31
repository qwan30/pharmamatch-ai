# PharmaMatch full-completion plan with ten agents

## Purpose

This plan takes the current checkout from local verification through complete project acceptance and release evidence. It covers application behavior, automated tests, browser QA from real user perspectives, data and security invariants, operations, external evidence, and independent release review.

The plan follows the `wf-qa` workflow. Every work package produces reproducible evidence. An unmeasured requirement remains `INCONCLUSIVE` and cannot be counted as complete.

## Current baseline

### Measured

- The repository has eight browser verification scopes recorded as passed in `artifacts/productionization/BROWSER_VERIFICATION.md`.
- The local Compose stack validates with `.env.wp01` and the required `PHARMAMATCH_CORE_ORIGIN` value.
- The DeepSeek provider smoke test has completed one bounded live request successfully.
- `tests/test_provider_smoke.py` and `services/ai/tests/test_provider_registry.py` pass in the current environment.
- `docs/release-checklist.md` still contains the pending AT-38 scenario.
- The current productionization packet records missing same-revision evidence for several suites and external gates.
- The working tree contains changes that must be bound to a clean release revision before final sign-off.

### Inferred

- The main remaining work is evidence convergence and release verification. It is not a single feature implementation.
- Browser automation covers important journeys, while manual exploratory QA and independent accessibility review still need explicit sign-off.
- Some external gates require authorized data, hosted services, or human review and cannot be closed by local automation alone.

## Definition of done

The project is complete only when every axis below has a passing artifact at the same release revision.

| Axis | Completion condition |
| --- | --- |
| Functional | Required product journeys pass for every supported role and state transition |
| Integration | Services, contracts, migrations, queues, object storage, identity and browser flows work together |
| Invariants and data | RLS, tenant references, audit, integer VND, idempotency, replay and recovery checks pass |
| Security | Authn, authz, revocation, prompt injection, malformed input, secret hygiene and isolation checks pass |
| Real surface and UI | Automated and manual browser QA pass on desktop, 375px mobile, Vietnamese and English |
| Regression | Full test suites, generated-client drift checks, release preflight and independent review pass |

## Execution rules

- Each agent owns the paths listed in this plan.
- Agents work in isolated worktrees when changing files.
- An agent must read the current checkout and nearby tests before editing.
- Every change follows one inner loop. Change, run the focused check, inspect evidence, then keep or revert.
- Agents must preserve unrelated working-tree changes.
- Generated clients are changed only through the contract and generation workflow.
- Synthetic data remains the default application data. `CALIBRATED_AUTO_ENABLED` remains `false` until an explicitly authorized release decision.
- No agent may send supplier orders or payments.
- No agent may mark an external gate as passed without an external artifact.
- Secret values must never appear in logs, screenshots, plans, commits or test artifacts.

## Work packages

### Agent 1. Baseline and impact lead

**Role**

Research analyst and integration planner.

**Owns**

- Read-only inspection of `docs/plan/`, `docs/release-checklist.md`, `artifacts/productionization/`, `scripts/ci/`, and git history
- Dependency map and same-revision evidence map
- Coordination ledger under `artifacts/verify/final/`

**Tasks**

1. Capture the frozen baseline and current revision.
2. Map every pending release scenario to an owner, prerequisite and artifact.
3. Identify stale evidence and evidence that references another revision.
4. Publish the execution ledger before other agents begin.

**Exit evidence**

- `artifacts/verify/final/baseline.md`
- `artifacts/verify/final/dependency-map.json`
- `artifacts/verify/final/evidence-ledger.tsv`

**Depends on**

None.

### Agent 2. Environment and stack operator

**Role**

Local infrastructure and boot verification engineer.

**Owns**

- `compose.yaml`
- `.env.example`
- `scripts/wp01/`
- `Makefile` only for boot and health fixes
- `artifacts/wp01/`

**Tasks**

1. Run `make bootstrap`, `make up`, `make migrate`, `make seed` and `make health`.
2. Verify service health, ports, identity bootstrap and synthetic data.
3. Verify `.env.wp01` and `.env.real` responsibilities remain separate.
4. Record reproducible startup and teardown commands.

**Exit evidence**

- Stack health transcript
- Environment contract report with redacted values
- Service inventory and teardown evidence

**Depends on**

Agent 1 baseline.

### Agent 3. Contract and generated-client gatekeeper

**Role**

OpenAPI and code generation engineer.

**Owns**

- `contracts/openapi/`
- `contracts/generated/`
- `apps/web/api/openapi.yaml`
- Contract tests and generation evidence

**Tasks**

1. Compare API contracts with actual handlers.
2. Run `make generate`.
3. Check generated-client drift.
4. Run `make test-contract` and repair only evidence-backed contract defects.

**Exit evidence**

- Contract diff report
- Generation transcript
- Drift check result
- Contract test report

**Depends on**

Agent 1 baseline. Agent 2 service endpoints available for live checks.

### Agent 4. Go Core and database invariants engineer

**Role**

Backend authorization, transaction and persistence specialist.

**Owns**

- `services/core/`
- `db/migrations/`
- `services/core/queries/`
- Core security and integration evidence under `artifacts/wp01/`, `artifacts/wp07/` and `artifacts/wp08/`

**Tasks**

1. Run Core unit and integration tests.
2. Verify tenant transactions, forced RLS, composite references and transaction-local roles.
3. Verify audit, idempotency, integer VND and approval invariants.
4. Run revocation, stale revision, replay and concurrent-write checks.

**Exit evidence**

- Go test report
- Database invariant report
- Authz and revocation report
- Idempotency and concurrency evidence

**Depends on**

Agents 1 and 2.

### Agent 5. AI provider and evaluation engineer

**Role**

Provider integration, model safety and evaluation engineer.

**Owns**

- `services/ai/`
- `scripts/provider_smoke.py`
- `evaluation/`
- `tests/eval/`
- `artifacts/eval/`

**Tasks**

1. Run AI unit tests and provider resilience tests.
2. Verify stub mode, real-provider configuration, bounded retries and fallback behavior.
3. Run the approved live smoke with redacted evidence.
4. Prepare AT-38 and M09 inputs, frozen hashes and per-slice metrics.
5. Keep calibrated automation disabled until the release gate explicitly authorizes it.

**Exit evidence**

- Provider smoke result
- AI test report
- Frozen evaluation manifest
- M09 metrics, errors and report
- Safety verdict and release eligibility verdict

**Depends on**

Agents 1, 2 and 3. AT-38 also depends on approved independent holdout data.

### Agent 6. Manual browser QA lead

**Role**

Exploratory QA engineer acting as real users.

**Owns**

- `artifacts/verify/manual-qa/`
- Defect reports under `artifacts/verify/manual-qa/defects/`
- No application source files

**Tasks**

1. Test Buyer, Reviewer, Manager, Admin, Finance, Warehouse and revoked-user personas.
2. Execute login, tenant switch, catalog, document, review, procurement, receiving, inventory, invoice, Copilot and export journeys.
3. Test loading, empty, error, retry, stale state, duplicate click, refresh, session expiry and reconnect behavior.
4. Test Vietnamese and English at desktop and 375px mobile widths.
5. Check keyboard navigation, focus behavior, labels, screen-reader semantics and visible error explanations.
6. Capture screenshots, console output, network failures and exact reproduction steps.

**Exit evidence**

- Manual test matrix
- Persona sign-off
- Defect register with severity and reproduction
- Screenshots or traces with secrets removed
- Manual accessibility review

**Depends on**

Agents 2, 3 and 4. Agent 6 starts after a healthy seeded stack exists.

### Agent 7. Playwright and browser regression engineer

**Role**

End-to-end automation engineer.

**Owns**

- `.agents/skills/verify-pharmamatch/`
- Browser test specifications and fixtures
- `artifacts/verify/` outputs for automated journeys

**Tasks**

1. Run the eight existing verifier scopes against the current worktree.
2. Add missing assertions discovered by manual QA.
3. Cover two or more distinct RBAC roles end-to-end for each affected workflow.
4. Verify mobile layout, locale, console, network and axe-core assertions.
5. Add regression coverage for every confirmed defect.
6. Keep assertions active. Do not hide failures with skipped tests.

**Exit evidence**

- Eight-scope browser report
- Playwright traces and screenshots
- Mobile and locale results
- Accessibility automation report
- Regression test mapping to defect IDs

**Depends on**

Agents 2, 3 and 6 findings. Agent 7 may run in parallel with Agent 6 after the stack is ready.

### Agent 8. Security and adversarial QA engineer

**Role**

Application security and abuse-case tester.

**Owns**

- `tests/security/`
- Security-specific test fixtures
- `artifacts/verify/security/`

**Tasks**

1. Test cross-tenant reads and writes, role escalation and revoked identities.
2. Test prompt injection in documents and chat.
3. Test malformed files, archive bombs, oversized inputs, formula injection and unsafe URLs.
4. Test duplicate requests, stale proposals, expired offers and replay attacks.
5. Check secret redaction, token placement, CSRF and server-side browser token handling.
6. Run `make test-security` and close findings through structural guards.

**Exit evidence**

- Security test report
- Abuse-case matrix
- No-unauthorized-write report
- Secret hygiene report
- Remediation evidence for each finding

**Depends on**

Agents 2, 3 and 4.

### Agent 9. Reliability and observability engineer

**Role**

Recovery, load and operations verification engineer.

**Owns**

- `infra/observability/`
- `scripts/backup/`
- `scripts/restore/`
- `docs/runbooks/`
- `artifacts/wp12/`

**Tasks**

1. Run worker crash, broker loss, lease expiry and stale fence tests.
2. Run backup and restore for PostgreSQL, MinIO, Qdrant and job state.
3. Verify reconciliation after recovery and no duplicate business writes.
4. Verify traces, metrics, dashboards, alerts and redacted payloads.
5. Run the approved load profile and record latency, errors and resource limits.

**Exit evidence**

- Recovery drill report
- Backup and restore report
- Observability dashboard export
- Trace and alert evidence
- Load report
- Operational runbook checks

**Depends on**

Agents 2 and 4. External observability requires explicit authorization.

### Agent 10. Independent release auditor

**Role**

Independent QA and release gate reviewer.

**Owns**

- `artifacts/verify/final/`
- `artifacts/productionization/`
- `docs/release-checklist.md` only for evidence links and status corrections

**Tasks**

1. Verify every DoD axis against raw artifacts from the same revision.
2. Re-run strict preflight and the required release commands.
3. Check that no pending scenario is silently marked passed.
4. Check that the worktree is clean and generated files are current.
5. Review hosted CI, staging, observability, accessibility, licensing, retention, PII and de-identification evidence.
6. Produce a Go, No-Go or Inconclusive verdict.

**Exit evidence**

- Final release checklist
- Same-revision evidence binding
- Independent review report
- Strict preflight transcript
- Final verdict

**Depends on**

All other agents and every external gate.

## Wave schedule

### Wave 0

- Agent 1
- Agent 2

This wave establishes the baseline, stack and ownership map.

### Wave 1

- Agent 3
- Agent 4
- Agent 5
- Agent 8

This wave closes contracts, Core, AI and security checks.

### Wave 2

- Agent 6
- Agent 7
- Agent 9

This wave closes real-user browser QA, automated browser regression, recovery and observability.

### Wave 3

- Agent 10

This wave performs independent release verification after all evidence is available.

## Shared handoff protocol

Each agent must publish the following before handoff.

1. Scope and owned paths.
2. Commands executed.
3. Exact exit codes.
4. Evidence paths.
5. Failed checks and remaining blockers.
6. Whether the result is `PASS`, `FAIL` or `INCONCLUSIVE`.
7. Any changed files and their revision.

An agent that finds a failure keeps the failure visible. The next agent may fix it only when the ownership map allows the change. A fix requires a focused regression test and a rerun of the original failing check.

## External gates

These gates require authorized inputs outside the local checkout.

- Independent holdout matching cases and audited documents for AT-38.
- Frozen evaluation manifest and sealed scorer hashes.
- Hosted CI on the release SHA.
- Staging or cloud deployment evidence.
- Neptune or Langfuse traces and live dashboard evidence.
- Manual WCAG 2.2 AA review by a qualified reviewer.
- Licensing, retention, PII and de-identification approval.

Until these artifacts exist, the release verdict is `INCONCLUSIVE` or `NO-GO`.

## Final command gate

The final auditor runs the project-required checks using `.env.wp01` for the local stack.

```powershell
make bootstrap
make up
make migrate
make seed
make health
make generate
make lint
make test
make test-contract
make test-integration
make test-security
make test-faults
make test-e2e
make recovery
make restore-drill
make observability
```

The final auditor also runs the strict release preflight and confirms that `AT-38` is no longer pending. A passing local suite cannot override an absent external artifact.

## Completion decision

The project is marked complete only when Agent 10 records `GO`, every DoD axis is `PASS`, all required evidence is bound to the release revision, the strict release gate passes and the release checklist contains no unresolved required scenario.
