# Final outer-loop verification

The first table records the historical baseline packet from 2026-12-29. Current continuation checks and the stable regenerated packet are recorded in the sections below.

Updated 2026-12-29T16:41:12Z UTC against HEAD fbe5d1d7c3116ece6ed400620f1bd2971b55f4cc. This is local synthetic-stack evidence and does not establish production readiness.

| Check | Result | Evidence |
|---|---|---|
| AI unit suite | 192 passed, 4 existing Celery deprecation warnings | uv run --project services/ai --frozen --no-sync python -m pytest -q services/ai/tests |
| Provider registry, resilience, extraction, and matching focus | 23 passed | focused AI provider and extraction/matching tests |
| Audit tests | 5 passed | py -3.12 -m pytest -q tests/eval/test_productionization_audit.py |
| Dataset and data-pipeline gates | passed | productionization audit recorded dataset-verify=0 and dp-lint dp-test=0 |
| Focused Go packages | passed | pinned Go 1.27.5 container, go test ./internal/procurement ./internal/copilot |
| Foundation live checks | passed | clean isolated compose project, test-foundation, response validation, RLS and concurrency assertions |
| Standalone security suite | 10 passed, 0 failed, 12 subtests, including the expiry-path test | artifacts/wp01/security-scenarios.log |
| Security database tests | passed, 1 existing live-fixture test skipped | artifacts/wp01/security-db.log |
| Browser verifier | 8/8 scopes passed, 56/56 steps passed, artifacts consistent, recording contract complete | artifacts/productionization/BROWSER_VERIFICATION.md |
| Browser scope tests | 2 passed | pnpm --dir .agents/skills/verify-pharmamatch test |
| Browser recording contract tests | 2 passed | node --test .agents/skills/verify-pharmamatch/scripts/recording.test.mjs |
| Browser TypeScript check | passed | verifier TypeScript check with strict options |
| Python contract tests | 14 passed | services/ai/scripts/wp01/test_contract.py |
| Go contract container target | historical baseline unverified | The original baseline packet recorded two Docker Desktop retries ending in unexpected EOF. The current continuation below supersedes that row with a passing `make test-contract` rerun |
| Current changed-file secret scans | 0 leaks in the two affected test files | gitleaks dir --redact --no-banner on each file |
| Historical secret scan | gitleaks git exited 1 on 3 historical generic-api-key matches in test fixtures | gitleaks git --redact --no-banner --log-opts="HEAD" |

The browser evidence is HEAD-pinned with a dirty source worktree. Provider live smoke, independent authorized holdout, hosted CI, Neptune observability, staging deployment, AT-38, and the full M09 release harness remain open blockers.

The local security and browser suites are current and passing. They do not establish provider, external-data, observability, staging, or production evidence.
## Current reruns

Updated 2026-12-29T16:56:12Z UTC. These reruns use the same working tree and preserve the limitations above.

| Check | Result | Evidence |
|---|---|---|
| AI unit suite rerun | 192 passed, 4 existing Celery deprecation warnings | services/ai/.venv/Scripts/python.exe -m pytest -q services/ai/tests |
| Provider registry and resilience rerun | 15 passed | py -3.12 -m pytest -q services/ai/tests/test_provider_registry.py services/ai/tests/test_provider_resilience.py |
| Productionization audit tests rerun | 5 passed | py -3.12 -m pytest -q tests/eval/test_productionization_audit.py |
| Browser scope tests rerun | 2 passed | pnpm --dir .agents/skills/verify-pharmamatch test |
| Browser recording-contract tests rerun | 2 passed | node --test .agents/skills/verify-pharmamatch/scripts/recording.test.mjs |
| Provider no-key health smoke | unconfigured, missing DEEPSEEK_API_KEY | MODEL_MODE=real with the provider key removed from the child process |
| Preflight | exit 0, strict_release_ok=false | py -3.12 scripts/ci/preflight.py --repo-root . --event-name local |

## Latest continuation checks

Updated 2026-12-30T01:36:59Z UTC against the same worktree. These checks remain local and synthetic-only.

| Check | Result | Evidence |
|---|---|---|
| Provider smoke unit tests | 5 passed | py -3.12 -m pytest -q tests/test_provider_smoke.py |
| Productionization audit tests | 7 passed | py -3.12 -m pytest -q tests/eval/test_productionization_audit.py |
| Provider smoke without credential | NOT_RUN, UNCONFIGURED, network_attempted=false | make provider-smoke ALLOW_LIVE=1 with DEEPSEEK_API_KEY explicitly removed from the child process |
| Synthetic validation smoke | PASS, 24 validation rows, 0 unsafe acceptances, release_eligible=false | python -m evaluation.scripts.run_eval under enforced stub defaults |
| Full productionization audit | exit 0, inventory 3,115 files | make productionization-audit |

The no-key provider smoke is a configuration fail-closed check. It is not live-provider validation and does not close the provider, holdout, staging, observability, hosted-CI, AT-38, or M09 release gates.

## Final stable regeneration

Updated 2026-12-30T01:58:04Z UTC after excluding generated `artifacts/eval` outputs from the inventory scope.

| Check | Result | Evidence |
|---|---|---|
| Productionization audit | exit 0, inventory 3,115 files | make productionization-audit |
| Provenance classes | derived/cache=2,697, synthetic=294, test fixtures=30, unknown=94 | artifacts/data-audit/inventory.json |
| Synthetic validation smoke | PASS, 24 validation rows, 0 unsafe acceptances, release_eligible=false | artifacts/productionization/baseline.json |
| Provider configuration smoke | NOT_RUN, UNCONFIGURED, network_attempted=false | artifacts/productionization/baseline.json |
| README evidence count | matches the stable audit inventory | README.md and artifacts/data-audit/inventory.json |

## Strict release gate check

Updated 2026-12-30T02:07:30Z UTC. The fail-closed release command exited 1 as expected because the external and full-evaluation prerequisites remain incomplete.

| Check | Result | Evidence |
|---|---|---|
| Strict release preflight | exit 1, strict_release_ok=false | py -3.12 scripts/ci/preflight.py --repo-root . --event-name local --strict-release |
| Reported blockers | full M09 plus frozen-test.sha256, pending AT-38 | preflight JSON and artifacts/productionization/OPEN_BLOCKERS.md |

## Continuation audit with full AI suite

Updated 2026-12-30T02:15:10Z UTC. The audit now runs the full AI unit suite as a recorded command.

| Check | Result | Evidence |
|---|---|---|
| Full AI unit suite in audit | 192 passed, 4 existing Celery deprecation warnings | artifacts/productionization/baseline.json and EXECUTION_LOG.md |
| Productionization audit | exit 0, inventory 3,115 files | make productionization-audit |
| Provider configuration smoke | NOT_RUN, UNCONFIGURED, network_attempted=false | artifacts/productionization/baseline.json |

Strict preflight rerun at 2026-12-30T02:15:24Z UTC exited 1 with the same fail-closed M09, frozen-test, and AT-38 blockers. See artifacts/productionization/OPEN_BLOCKERS.md.

## Holdout intake gate check

Updated 2026-12-30T02:16:07Z UTC. The intake command correctly failed closed because no private `PM_EVAL_PROOF_DIR` was provided.

| Check | Result | Evidence |
|---|---|---|
| Holdout intake without approved path | exit 2 through Make, invalid or incomplete private inventory | make eval-check-intake |
| Required private contract | membership.jsonl, labels.jsonl, documents.jsonl, reviews.jsonl outside checkout | evaluation/README.md |

## Continuation after SupplierPortal contract fix

Updated 2026-12-30T03:55:00Z UTC. Core and the BFF now accept the special `SupplierPortal` role in identity responses while ordinary member-management writes remain restricted to managed roles. The response-only contract behavior is covered by `scripts/wp01/test_contract.py`.

| Check | Result | Evidence |
|---|---|---|
| Core contract suite | 15 passed | `uv run --project services/ai --frozen python scripts/wp01/test_contract.py` |
| Core live contract validation | 16 authenticated operations passed | `uv run --frozen --project services/ai python scripts/wp01/validate_live.py` |
| Web typecheck | passed | `pnpm --dir apps/web typecheck` |
| Web lint and design-token guard | passed | `pnpm --dir apps/web lint` |
| Web production build | passed | Docker web image build |
| Web unit/component suite | 114 passed in 20 files | `pnpm --dir apps/web test` |
| Catalog browser scope | 10/10 steps passed | `artifacts/verify/catalog-and-indexing/test-results.json` |
| Fresh foundation browser scope | historical baseline not rerun | The original packet recorded Docker unavailability at that point. The current eight-scope verifier packet is recorded separately below |

The latest packet remains local and synthetic-only. The fresh foundation browser result is intentionally not marked passed.

## Generated client formatting and host Go verification

Updated 2026-12-30T04:02:00Z UTC. The pinned Go 1.27.5 toolchain was used from a temporary directory because Docker Desktop remains unavailable.

| Check | Result | Evidence |
|---|---|---|
| Generated Go client formatting | passed | `gofmt -w contracts/generated/go` with Go 1.27.5 |
| Core API package | passed | `go test ./cmd/api` |
| Procurement and copilot packages | passed | `go test ./internal/procurement ./internal/copilot` |
| Diff whitespace | passed | `git diff --check` |

This host-side verification does not replace the isolated Docker stack or external release evidence.

## Full Go Core suite

Continuation verification passed all Go Core packages with the temporary pinned Go 1.27.5 toolchain using go test ./... from services/core. Docker-backed integration and external release gates remain unresolved.

## Capacity-recovered rerun

Updated 2026-12-30T22:18:39Z UTC. Dataset tests passed 25 with 6 documented skips, data-pipeline Ruff and tests passed, and the full productionization audit completed with both dataset and data-pipeline return code 0. The audit used D:\pm-pharmamatch-temp for temporary files because the default C: temp volume was capacity constrained.

## Synthetic comparison limitation

A reproducible comparison run produced safety_verdict=FAIL and candidate_gate=NOT_ELIGIBLE because stub mode made zero automatic decisions across zero independent groups. Its retrieval and oracle-structured diagnostics remain development-only and do not satisfy AT-38 or create release evidence.

## Plan and CI verification

py -3.12 scripts/ci/verify_plan_and_cicd.py passed 7/7 checks, including workflow security, preflight self-test, plan links, traceability, privacy/secret hygiene, original-input integrity, and anti-slop checks.

## Independent security review

The ignored .env.real file contained a plaintext provider credential. Its DEEPSEEK_API_KEY value was cleared without exposing it in output, and provider-focused tests passed 21/21. Credential revocation and rotation remain required.

## Credential remediation recheck

.env.real now contains an empty DEEPSEEK_API_KEY, is not tracked, and the repository secret-hygiene/plan verification passed 7/7. The previously exposed credential still requires revocation outside this workspace.

## Evidence contract recheck

Verifier scope tests passed 2/2, recording-contract tests passed 2/2, and focused productionization/provider tests passed 13/13. The 8/8 browser ledger remains structurally consistent while external release gates remain open.

## Latest local rerun

Updated 2026-12-30T20:30:32Z UTC. The eight verifier artifacts are full and passed on revision `fbe5d1d7c3116ece6ed400620f1bd2971b55f4cc`, with `full_ready=true`. Strict preflight remains fail-closed only for runnable full M09 plus `frozen-test.sha256`, the pending checklist row, and AT-38. This does not close external provider, hosted CI, staging, observability, WCAG, licensing, retention or PII gates.

## Latest current-stack continuation

Updated 2026-12-30T22:18:39Z UTC. Docker Engine version 28.5.1 responded successfully and the local stack reported 13 `pmwp01` services healthy.

| Check | Result | Evidence |
|---|---|---|
| Core contract rerun | PASS, 15 Python tests plus Go API and TypeScript generated-client checks | `mingw32-make test-contract` |
| Full E2E rerun | PASS, eight enabled full journeys and their API/browser/invariant checks completed | `PM_VERIFY_COMPARISON=.../manifest.json mingw32-make test-e2e` |
| Recovery migration rerun | PASS, migrations completed through version 24 | `mingw32-make recovery` |
| Local observability | PASS, live rerun completed at 2026-12-30T22:30:00Z UTC | `artifacts/wp12/observability-local-verification.md` |
| Fresh foundation browser scope | not rerun in this continuation | No new browser artifact was created |

The historical rows above that recorded Docker unavailability describe earlier attempts. The current rerun confirms local Docker availability. External provider, hosted CI, staging, qualified WCAG, licensing, retention, PII and AT-38 gates remain unproven.
