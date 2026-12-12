# 08: Multi-Pass Verification & Independent Audit Report

> **Audit Scope:** All 10 authoritative plan documents (`README.md`, `00`-`08`) in `docs/plan/`, all 4 GitHub Actions workflows in `.github/workflows/`, `.github/dependabot.yml`, `.github/CODEOWNERS`, and CI scripts in `scripts/ci/` (`preflight.py`, `release_gate.py`, `verify_plan_and_cicd.py`, `original-inputs.sha256`). [09-plan-review.md](./09-plan-review.md) is preserved intact as the pre-WP01 readiness review and excluded from Gate 4 traceability coverage counts.
> **Verification Protocol:** Loop A from [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md) (`Deterministic 7-Gate Validator -> Clean-Context Adversarial Review -> Remediation -> Final Convergence Re-Check`).
> **Evidence Label & Scope Boundary:** All timings, counts, exit codes, and outputs below are `measured` locally on `d:\projects\buymed-project` on 2026-12-12. Local validation proves script/schema/plan invariants locally and does NOT substitute for a passing hosted GitHub Actions run on the exact pushed commit.

---

## 1. Swarm & Research Provenance Log

| Source / Agent | Method | Verified Output / Scope |
|---|---|---|
| `agent-reach` (Jina/Exa) | `agent-reach web read` / `web search` | Live `buymed.com`, `thuocsi.vn`, live BeBee/ITviec Applied AI Engineer JD, and verbatim `openclaw/openclaw/main/.github/workflows/ci.yml` (`measured`, exit `0`). |
| `arch-poteto` (Swarm Worker) | Read `spec (5).md` + Poteto Pyramid | Authored [02-poteto-agentic-architecture.md](./02-poteto-agentic-architecture.md) and [03-work-packages-execution-roadmap.md](./03-work-packages-execution-roadmap.md). |
| `intel-buymed` (Swarm Worker) | Read live crawl + JD + anonymized domain patterns | Authored [01-buymed-company-and-jd-alignment.md](./01-buymed-company-and-jd-alignment.md) and [07-career-portfolio-execution-playbook.md](./07-career-portfolio-execution-playbook.md). |
| `ux-featuremap` (Swarm Worker) | Read `design (2).md`, `spec (5).md` §14, BuyOps `.jpg` | Authored [04-ui-ux-design-and-feature-map.md](./04-ui-ux-design-and-feature-map.md). |
| `verify-architect` (Swarm Worker) | Read `spec (5).md` §§2.4, 8.5, 11, 12, 16, 17, 22 | Authored [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md). |
| `cicd-openclaw` (Swarm Worker) | Read OpenClaw `ci.yml` + `spec (5).md` §§19-21 | Authored `.github/workflows/{ci,evaluation,deploy,verification-factory}.yml`, `dependabot.yml`, `CODEOWNERS`, `scripts/ci/{preflight,verify_plan_and_cicd}.py`, and [06-cicd-and-devops-blueprint.md](./06-cicd-and-devops-blueprint.md). |
| `Independent Adversarial Auditor` (`research` subagent) | Clean-context read-only `interrogate` audit | Independently audited all 10 plan files, 4 workflows, 2 governance files, and 2 CI scripts; uncovered 21 concrete defects (`1 CRITICAL`, `8 HIGH`, `8 MEDIUM`, `4 LOW`). |
| `coordinator` | Master synthesis, remediation dispatch & Pass 3 sign-off | Authored [README.md](./README.md), [00-master-executive-plan.md](./00-master-executive-plan.md), and this report. |

---

## 2. Pass 1: Initial Deterministic Gate Baseline (`measured`)

Command executed: `python scripts/ci/verify_plan_and_cicd.py --repo-root d:\projects\buymed-project`

- **Pass 1a Result:** `FAIL (6/7 passed)` (exit `1`).
  - Baseline expected finding: `docs/plan/08-verification-audit-report.md` did not exist yet (1 missing file + 4 incoming relative links).
  - Coordinator self-check finding: Em/en dash scan caught 2 em-dashes + 7 en-dashes in `00-master-executive-plan.md` and 2 em-dashes + 3 en-dashes in `README.md` (all other 7 plan files had `0/0`). Fixed prior to Pass 1b.
- **Pass 1b Result (after creating baseline `08` and removing dashes):** `PASS (7/7 passed, 0 errors, exit 0)`.

---

## 3. Pass 2: Independent Clean-Context Adversarial Review (`interrogate`) & Remediations

An independent clean-context `research` subagent (zero write overlap with authors) audited every deliverable and returned `ISSUES` with **21 concrete findings** (`1 CRITICAL`, `8 HIGH`, `8 MEDIUM`, `4 LOW`). All 21 findings were fixed across the responsible owners before Pass 3:

| # | Severity | Finding Summary | Remediation Applied (`measured`) | Status |
|---|---|---|---|---|
| 1 | **CRITICAL** | `scripts/ci/verify_plan_and_cicd.py` embedded split/escaped private literals inside `PRIVACY_BLOCKLIST_PATTERNS`. | Deleted all private literals from committed source; replaced with generic structural leak regexes (`\binternal\.[a-z0-9.-]+\.vn\b`, secret patterns) + optional runtime `PRIVACY_DENYLIST_PATH` loader with redacted rule-index reporting. | **FIXED** |
| 2 | **HIGH** | `scripts/ci/preflight.py` `_compute_trust()` failed open to `trusted` on deleted-fork PRs (`PR_HEAD_REPO=""`). | Failed closed: on `pull_request`, missing or mismatched `repository` / `pr_head_repo` returns `("fork", "readonly", False)`. Verified via automated Gate 2 subprocess test. | **FIXED** |
| 3 | **HIGH** | `ci.yml` `converted_to_draft` canceled active PR CI then immediately launched a duplicate full run. | Added `--event-action` to `preflight.py` and wired `EVENT_ACTION` in `ci.yml`; `pull_request` + `converted_to_draft` short-circuits all `run_*` stripes to `false` with `short_circuit_reason="converted_to_draft"`. | **FIXED** |
| 4 | **HIGH** | `ci.yml` `secret-and-sca-scan` lacked `pull-requests: read` required by `gitleaks/gitleaks-action@v2` on PRs. | Added `permissions: { contents: read, pull-requests: read }` to `secret-and-sca-scan`. | **FIXED** |
| 5 | **HIGH** | `deploy.yml` missed Docker registry auth, `terraform`/`kubectl`/GKE credential steps, Kustomize `@sha256` digest substitution, 6 isolated worker images (`spec.md` §19.2), `core-dispatcher` rollout, `validated_digest` promotion branch, and dry-run tag fallback. | Added `token_format: access_token` + `docker/login-action@v3`, `hashicorp/setup-terraform@v3`, `google-github-actions/get-gke-credentials@v2`, `kustomize edit set image`, all 10 runtime services (`web`, `core-api`, `core-dispatcher`, `ai-api`, 6 isolated `worker-*` images), `validated_digest` skip-rebuild promotion path, and safe dry-run local tags + `terraform validate`. | **FIXED** |
| 6 | **HIGH** | Missing toolchains/services in `ci.yml` (`e2e-and-eval-smoke`, `integration-stack`, `contracts-and-parity`) and `verification-factory.yml` (`loop-b-fault-and-formal-check`). | Added Python/`uv`/Node/`pnpm`/Playwright/`make up`+`make down` to `e2e-and-eval-smoke`; guarded `setup-go` on `has_core_go == 'true'`; added `setup-uv` + pinned MinIO container to `integration-stack`; added Go/Python/`uv`/`make up`+`make down` to `loop-b-fault-and-formal-check`. | **FIXED** |
| 7 | **HIGH** | Verdict jobs (`ci-verdict`, `eval-summary`, `factory-verdict`) allowed silent `'skipped'` results even when scheduled `== 'true'`. | Wired activation flags (`RUN_*`, `SHORT_CIRCUIT_REASON`, `HAS_EVAL`, `VALIDATED_MODEL_MODE`, `HAS_VERIFY_SKILL`, `HAS_FAULT_SUITE`, `MODE_SELECTED`) into all 3 verdict jobs so scheduled lanes fail if `'skipped'`. | **FIXED** |
| 8 | **HIGH** | `ci.yml` `target_ref` input was validated and then ignored by checkout and `preflight.py`. | Propagated validated `target_ref` into `checkout_ref` output and all downstream `actions/checkout@v4` calls + `HEAD_SHA`. | **FIXED** |
| 9 | **HIGH** | `docs/plan/README.md` stated `evaluation.yml` runs on PRs, contradicting `evaluation.yml` triggers. | Updated `docs/plan/README.md` to state manual/weekly triggers for `evaluation.yml` and PR stub smoke in `ci.yml`. | **FIXED** |
| 10 | **MEDIUM** | Action tags (`@v4`/`@v5`/`@v6`) vs full 40-char commit SHAs in `06-cicd-and-devops-blueprint.md`. | Kept honest verified major tags on Day-0 (host TLS proxy blocks live SHA resolution; zero fabricated SHAs) and documented mandatory `WP01` `pinact run` 40-char SHA lock under `ADR-0002` in `06-cicd-and-devops-blueprint.md`. | **FIXED** |
| 11 | **MEDIUM** | Multi-commit push on a new branch (`before == 0000...`) only diffed `HEAD~1..HEAD` in `preflight.py`. | Zero-SHA `push` now returns `diff_source="new_branch_push"`, `diff_available=False` (fail-safe full scope). | **FIXED** |
| 12 | **MEDIUM** | Brittle `git status --porcelain` parsing without `-uall` or `-c core.quotePath=false`. | Switched to `git -c core.quotePath=false status --porcelain -uall` with proper quote/rename handling. | **FIXED** |
| 13 | **MEDIUM** | Conflicting TLA+ paths/casing (`formal/*.tla` vs `formal/tla/*.tla`). | Standardized across `02`, `03`, and `05` on `formal/tla/JobOutboxLeaseFencing.tla`, `formal/tla/ProcurementStockLedger.tla`, and `formal/tla/CopilotActionProposal.tla`. | **FIXED** |
| 14 | **MEDIUM** | Mismatched eval `CONFIG=` IDs (`exact_only` vs `baseline-exact`) and frozen manifest filenames (`test-v1.sha256` vs `frozen-test.sha256`). | Standardized hyphenated `CONFIG=` names (`baseline-exact`, `hybrid-rerank-gates`, `calibrated-policy`, `copilot-primary`) in `05` and `datasets/manifests/frozen-test.sha256` across `02`, `03`, `05`. | **FIXED** |
| 15 | **MEDIUM** | Conflicting PostgreSQL RLS GUC (`app.current_tenant_id` vs `app.tenant_id`). | Standardized on `app.current_tenant_id` across `02`, `05`, and `07`. | **FIXED** |
| 16 | **MEDIUM** | `osv-scanner` cited in plan docs `01`/`02`/`05`/`07` but absent from `ci.yml`. | Added lockfile-gated `ghcr.io/google/osv-scanner:v1.9.2` step to `ci.yml` `secret-and-sca-scan` and aligned wording across `01`, `06`, `07`. | **FIXED** |
| 17 | **MEDIUM** | `02` repo tree missed Day-0 CI files and `AGENTS.md` template referenced `docs/spec.md`/`docs/DESIGN.md`. | Added all live Day-0 CI/governance files to `02` tree and updated `AGENTS.md` template to reference `docs/spec (5).md` and `docs/design (2).md`. | **FIXED** |
| 18 | **LOW** | Cross-plan CLI/path/count drift (`--all` vs `all`, `artifacts/<feature>` vs `artifacts/verify/<feature>`, token guard script, workspace filter, restore script, 22 vs 23 screen groups). | Standardized everywhere across `02`-`05` and `verification-factory.yml`: `pnpm verify all`, `artifacts/verify/<feature>/`, `tools/architecture-lint/web_token_guard.mjs`, `@pharmamatch/web`, `scripts/restore/drill.sh`, `22 screen groups (41 routes)`. | **FIXED** |
| 19 | **LOW** | `verify_plan_and_cicd.py` Gate 3/5/7 gaps vs `05` description. | Upgraded Gate 3 (Mermaid HTML tag + unquoted-paren guards), Gate 5 (root `.gitignore`/`*.md`), and Gate 7 (`0` em/en dashes in `docs/plan/*.md`); aligned `05` description. | **FIXED** |
| 20 | **LOW** | `verify_plan_and_cicd.py` Gate 2 lacked fork/deleted-fork/`converted_to_draft`/`--github-output` assertions. | Added all 5 subprocess self-test cases into Gate 2 of `verify_plan_and_cicd.py`. | **FIXED** |
| 21 | **LOW** | Planning DoD checkboxes in `00-master-executive-plan.md` remained unchecked. | Checked off upon Pass 3 convergence below. | **FIXED** |

---

## 4. Pass 3: Historical Local Baseline & Scope Limits (`measured` on `f6946e0`)

Pass 3 established a local `7/7 PASS` on commit `f6946e0` before the pre-WP01 readiness review ([09-plan-review.md](./09-plan-review.md)). That review subsequently surfaced three important limits of the Pass 3 checks that are now closed in Pass 4 below:

1. **Hosted CI Failure (`H1`):** Local YAML validation on `f6946e0` did not resolve third-party action tags against GitHub; hosted CI run `48997494072` failed during `secret-and-sca-scan` setup because `aquasecurity/trivy-action@0.28.0` could not be resolved.
2. **Gate 4 Loose Corpus Matching (`M4`):** Pass 3 Gate 4 matched tokens across all Markdown in `docs/plan/`, so deleting an authoritative `AT-15` table row in `03-work-packages-execution-roadmap.md` still passed Gate 4.
3. **Gate 6 Size-Only Check (`M4`):** Pass 3 Gate 6 only checked `st_size > 0`, so replacing `docs/spec (5).md` with one byte still passed Gate 6.

---

## 5. Pass 4: Remediation of Pre-WP01 Readiness Review ([09-plan-review.md](./09-plan-review.md))

All **13 findings** (`6 High`, `6 Medium`, `1 Low`) recorded in [09-plan-review.md](./09-plan-review.md) were remediated across `.github/`, `scripts/ci/`, and `docs/plan/` while leaving [09-plan-review.md](./09-plan-review.md) intact as the review record:

| ID | Priority | Remediation Applied (`measured`) | Local Verification Proof |
|---|---|---|---|
| `H1` | **High** | Resolved all 17 third-party actions across all 4 workflows via live `git ls-remote` to full 40-char commit SHAs, including `aquasecurity/trivy-action@ed142fd0673e97e23eac54620cfb913e5ce36c25 # v0.36.0` (verified clean post-March-2026 commit and `action.yaml` inputs). Upgraded Gate 1 to require 40-char SHA pinning on every external `uses:`. Updated `06`, `00`, `README`, `08` to require a passing hosted `ci-verdict` run on the pushed revision before claiming green CI. | Gate 1 `PASS`; negative mutation Probe 3 (reverting Trivy to `@0.28.0`) exits `1` (`FAIL`). Hosted `ci-verdict` pending push. |
| `H2` | **High** | Separated Per-Work-Package Merge Gates from the Final Full-Release Gate in `03` §4 and `04` §4. Scoped `WP01` to `--scope wp01-foundation` (warehouses, membership revocation, idempotency, `pgx` RLS pool reuse); phased `AT-15` across `WP06` (`apply-offers` + wrong-type rejection), `WP07` (`apply-purchase-list`), and `WP08` (`apply-invoice` + zero-duplicate replay); scoped `WP09` to `--scope wp09-copilot`, `WP10` to `--scope wp10-exports`, and `WP11` to full Journey 8 + `AT-38`. Final release fails if any scenario remains pending. | Cross-checked across `03`, `04`, `05`; Gate 3 & Gate 4 `PASS`. |
| `H3` | **High** | Replaced `SET LOCAL app.current_tenant_id = $1` with `SELECT set_config('app.current_tenant_id', $1, true)` across `00`, `01`, `02`, `03`, `04`, `07`, preserving `SET LOCAL ROLE pharmamatch_app` (`NO BYPASSRLS`) and the fail-closed RLS policy. Added mandatory `WP01` PostgreSQL 16 + `pgx` single-connection `0, 1, 0, 1, 0` reuse test. | Zero remaining `SET LOCAL app.current_tenant_id` hits across all plans (`measured`). |
| `H4` | **High** | Replaced `lease_until > now()` with lock-first (`SELECT ... FOR UPDATE`) + `lease_until > clock_timestamp()` on both `heartbeat` and `complete` in `02` and `03` (`WP03`), extending `AT-32` to require `409 STALE_FENCE` and zero outputs/next jobs/outbox writes even before reconciler token advancement. Strengthened `JobOutboxLeaseFencing.tla` `NoStaleFenceCommit` in `05` to record lease validity and commit clock at transition. | Zero remaining `lease_until > now()` hits (`measured`). |
| `H5` | **High** | Added `scripts/ci/release_gate.py` enforcing the 4-case release verdict matrix tied to candidate `commit_sha`, `model_versions`, `policy_version`, `index_generation`, and `dataset_sha256` (mandatory Metrics `1-8`, `10-11`, `14-17` never waived by `CALIBRATED_AUTO_ENABLED=false`). Hardened `evaluation.yml` (`release_candidate` guard rejecting stub/smoke/validation for release), wired `release_gate.py resolve-eval-run` + `actions/download-artifact` + `validate-eval` into `deploy.yml`, tightened `preflight.py --strict-release` so 5 placeholder files fail closed, and fixed `05` Loop B Stage 7 and §4.3. | `release_gate.py self-test` `PASS` (12/12); Gate 2 `strict_release_five_placeholders_blocked` `PASS`. |
| `H6` | **High** | Changed Gate B milestone tag in `07` from `v0.5.0-ai-core` to `milestone/ai-core`. Added `!v*-*` exclusion to `deploy.yml` `push.tags` and strict `^v(0\|[1-9][0-9]*)\.(0\|[1-9][0-9]*)\.(0\|[1-9][0-9]*)$` check in `release-readiness-gate` + Gate 1 enforcement. Replaced single `image_digest` promotion with verified 10-service `staging-release-manifest.json` (`build-manifest`, `validate-manifest`, `emit-kustomize-args`, and service-by-service `verify-rendered` Kustomize comparison before migration/apply). | Gate 1 `PASS`; Probe 4 tag regex `PASS`; `release_gate.py self-test` H6 10-service, single-digest rejection, and rendered YAML mismatch tests `PASS`. |
| `M1` | **Medium** | Clarified process network boundaries across `02`, `03` (`WP03`), and `05`: `worker-scan` holds only internal connections (Redis broker, signed Object Storage GET, Go Core `/internal/v1/jobs/*`) and passes file bytes to a separate network-isolated, credential-free scanner sandbox. Added WP03 tests for valid upload completion and rejected fixtures with `0` parser/model invocations. | Cross-checked across `02`, `03`, `05`; Gate 3 `PASS`. |
| `M2` | **Medium** | Updated `05` §4.1-4.3, `03` (`WP11`), and `scripts/ci/release_gate.py` to report Metric 9 separately by decision path (`VERIFIED_IDENTIFIER` vs `CALIBRATED_AUTO`) so exact matches never dilute calibrated Clopper-Pearson LCB (`590` exact + `10` calibrated blocked when enabled). Replaced combined-pair split checks with independent disjointness checks on `product_family_id`, `supplier_id`, and `layout_template_id` separately, plus a required failing leakage fixture and frozen sampling unit. | `release_gate.py self-test` (`clopper_pearson_exact_bounds`, `m2_pooled_590_exact_10_calibrated_blocked_when_enabled`, `family_leakage`) `PASS`. |
| `M3` | **Medium** | Upgraded `scripts/ci/preflight.py`, `ci.yml`, `evaluation.yml`, `verification-factory.yml`, `03`, `04`, and `06` to distinguish `has_eval_data`, `has_eval_smoke`, and `has_eval_full`, plus `has_verify_skill_doc`, runnable `has_verify_skill`, and `verify_skill_full_ready` (`--enabled` vs `all`), failing closed (`exit 1`, `activation_errors`) when an activated runner is deleted. | Gate 2 M3 subprocess suite (`data_only`, `smoke_runnable`, `full_ready`, `deleted_runner_fail_closed`, `verify_doc_only`, `verify_partial_wp01`, `verify_deleted_fail_closed`) `PASS`. |
| `M4` | **Medium** | Upgraded Gate 4 to validate authoritative mapping tables directly in `00`-`05` while excluding review/audit reports (`08`, `09`). Added trusted `scripts/ci/original-inputs.sha256` and upgraded Gate 6 to verify byte-exact SHA256 digests. Strengthened `CopilotActionProposal.tla` `IdempotencyHashStrictness` in `05` to model incoming vs stored hashes requiring `409` and unchanged `consumedDraftIds`. Narrowed claims in this audit report. | Negative Probe 1 (deleting `AT-15` row in `03`) fails Gate 4 (`exit 1`); Negative Probe 2 (1-byte `spec (5).md`) fails Gate 6 with exact SHA256 mismatch (`exit 1`). |
| `M5` | **Medium** | Updated `07` §3.2, §3.3 `sequenceDiagram`, and §5: added `Next.js Web BFF` between actors and Go Core (no direct `Buyer -> AI`), separated Copilot draft confirmation (ending in `DRAFT`, replay leaves 1 `DRAFT` and no submission per `AT-29`) from separate Buyer submit before independent approval, moved background worker-kill fault start to Step 2 (or labeled prior CI run) to match 90s default lease + 30s reconciler timing, and moved final frozen-test demo recording to Gate D after `WP11` (Gate C dry-run labels `validation` split). | Zero `Buyer->>AI:` arrows remain; Gate 3 Mermaid check `PASS`. |
| `M6` | **Medium** | Documented Solo Maintainer Mode vs Team / Multi-Maintainer Mode in `06` §5.3 & §6.1 and `.github/CODEOWNERS` header so `main` rulesets never deadlock `@qwan30` via GitHub's self-approval ban; required adding a second eligible reviewer per path and passing an owner-authored test PR before enabling Code Owner enforcement. | Checked `.github/CODEOWNERS` and `06` §5.3/§6.1. |
| `L1` | **Low** | Updated `00`, `01`, and `07` to separate Buymed JD role/integration requirements (Python/FastAPI AI services integrating with Golang and Next.js) from project architecture choices aligned with desirable JD experience (PostgreSQL RLS, Qdrant, Redis/Celery, Kubernetes, GCP), and restructured `07` §2.1 README blueprint to lead with one measured OCR-to-review example, its failure cases, and the baseline comparison. | Cross-checked across `00`, `01`, `07`. |

### 5.1 Pass 4b: Independent Clean-Context Adversarial Audit & Final Fixes (`measured`)

After Pass 4a landed, a clean-context `research` subagent (`Independent Plan & CI Auditor`) audited all 13 findings directly against `.github/`, `scripts/ci/`, `.gitignore`, and `docs/plan/` (including live `git ls-remote` of all 17 action SHAs and `bash -n` on all 43 workflow `run:` blocks). It confirmed `10/13 PASS` immediately and surfaced **6 concrete residual bugs**, all fixed before final convergence:

1. **HIGH (`deploy.yml` cross-run artifact flow):** Replaced gitignored checkout paths (`eval_manifest_path`/`staging_manifest_path`, which cannot embed their own `github.sha`) with immutable GitHub Actions run-ID artifact downloads (`eval_run_id` auto-resolved or explicit, `staging_run_id` for direct `production-demo` promotion, via `actions/download-artifact` `run-id:` + `github-token:` with `actions: read`).
2. **HIGH (`release_gate.py` null service bypass):** `validate_staging_manifest()` now rejects `null` or non-object service entries instead of skipping them, with regression test added to `self-test`.
3. **MEDIUM (`evaluation.yml` smoke `make dataset`):** Gated `make dataset` on non-smoke / `test` split / `has_eval_full == 'true'` so smoke-only runs do not fail when only `has_eval_smoke` is active.
4. **MEDIUM (`release_gate.py` `bool`/finite guards):** Guarded `isinstance(val, bool)` on `split_disjointness` integer overlap axes and added `math.isfinite` + non-negative/range checks on `calibration_ece`, `group_bootstrap_95_lcb`, `eligible_coverage`, and mandatory metrics, with regression tests added to `self-test`.
5. **MEDIUM (`verification-factory.yml` runner setup):** Added `pnpm install --frozen-lockfile` and `pnpm exec playwright install --with-deps chromium` inside `.agents/skills/verify-pharmamatch` before running `verify`.
6. **LOW (`03` & `06` prose sync):** Aligned `03` WP07 CLI command to `--scope wp07-procurement` and updated remaining `@v4` prose references in `06` to SHA-pinned descriptions.

### 5.2 Pass 4 Final Local Verification Summary (`measured`)

| Local Check | Command | Observed Result | What It Establishes (and Does Not Establish) |
|---|---|---|---|
| 7-gate deterministic validator | `python scripts/ci/verify_plan_and_cicd.py --repo-root .` | `Overall: PASS (7/7 passed, 0 errors, exit 0)` | Proves local YAML security/40-char SHA pinning, preflight & release-gate self-tests, Mermaid/links, authoritative traceability (excluding `08`/`09`), privacy/secrets, byte-exact SHA256 of original 4 inputs, and anti-slop/dash hygiene. Does NOT substitute for hosted GitHub Actions execution. |
| Preflight normal & strict | `python scripts/ci/preflight.py` / `--strict-release` | Normal `exit 0` (`run_plan_ci_gate=true`, `activation_errors=[]`); `--strict-release` `exit 1` (10 missing app/harness prerequisites) | Proves fail-closed release gating and zero premature smoke/verify activation on Day 0. |
| H5/M2/H6 release gate suite | `python scripts/ci/release_gate.py self-test` | `PASS` (`12/12` cases, `exit 0`) | Proves Clopper-Pearson bounds (`598`/`947`/`1258`/`10`), all 4 H5 verdict cases, M2 calibrated-subset isolation & bool/finite checks, `resolve-eval-run` commit matching, and H6 10-service manifest (including null-entry block) + rendered YAML verification. |
| Workflow bash syntax check | `bash -n` across all 45 `run:` blocks in `.github/workflows/*.yml` | `BASH_SYNTAX_OK blocks=45` (`exit 0`) | Proves zero shell syntax errors across all 4 workflows. |
| Negative mutation probes | Isolated temp-copy probes (Probes 1-4) | `ALL_NEGATIVE_PROBES_PASSED` (`exit 0`) | Proves Gate 4 fails when `AT-15` row is removed from `03`, Gate 6 fails when `docs/spec (5).md` is replaced with 1 byte, Gate 1 fails when Trivy reverts to `@0.28.0`, and H6 tag regex blocks `milestone/ai-core` and `v0.5.0-ai-core`. |
| Secret & SCA scanners | `gitleaks detect --source .` / `osv-scanner scan source -r .` | Gitleaks `exit 0` (`7` commits, `0` leaks); OSV-Scanner reports no package sources (Day 0) | Proves zero committed secrets in git history; dependency scanning activates in `WP01` when lockfiles land. |

---

## 6. Final Sign-Off Verdict

- **Local Loop A Status:** **PASS (`7/7` upgraded gates, `0` errors; all 13 findings from [09-plan-review.md](./09-plan-review.md) remediated locally)**.
- **Hosted CI Gate Remaining Before First WP01 PR (`H1`, `M6`):** Push this revised commit to `qwan30/pharmamatch-ai` and confirm hosted GitHub Actions `ci-verdict` (including `secret-and-sca-scan` with SHA-pinned `aquasecurity/trivy-action@ed142fd0673e97e23eac54620cfb913e5ce36c25`) passes on the exact same commit SHA, and apply the Solo Maintainer branch ruleset (or add a second eligible reviewer to `.github/CODEOWNERS` before enabling Code Owner approval).
- **Scope Boundary Confirmed:** Zero application source directories (`apps/`, `services/`, `db/`) created; all 4 original user inputs match `scripts/ci/original-inputs.sha256` byte-for-byte.

## WP01 baseline recheck, 13 December 2026

The historical verdict above predates the [second review](./10-plan-recheck.md) and [frontend](./12-frontend-handoff.md). The current local baseline includes the uncommitted frontend over `f6946e0`. Hosted validation is pending. The [old main run](https://github.com/qwan30/pharmamatch-ai/actions/runs/48997494072) failed.

- R1 and R2 now separate the authorized manager from the Buyer, compare foreign and unknown writes, and defer dependent steps by scope. The WP03 lease model uses a strict comparison at completion.
- R3 and R8 have regression coverage in `py -3.12 scripts/ci/test_foundation.py`. All five new checks failed before the changes and passed after them. The Windows checkout uses LF attributes for original Markdown and binary attributes for the image.
- Release remains blocked on R4 (AI owner must reject candidate drift and impossible metrics), R5 (evaluation owner must derive independent sample counts), R6 (CI owner must prove the producing run, artifact digest, all lockfiles and zero pending checks at the tested SHA) and R7 (release owner must verify all rendered staging images before applying them). Keep model calibration and deployment disabled.

See `artifacts/wp01/` for the local validator transcript, revision and review evidence. A passing plan check alone cannot authorize the WP01 merge.

An independent reviewer approved local foundation work over `f6946e0` on 13 December. The reviewer reproduced 7/7 validator gates, 5/5 foundation tests, 12 release self-tests and the named versus enabled scope check. Fresh Windows clones under both autocrlf modes kept all four hashes. Strict release stopped with eight missing prerequisites. Hosted CI, native Linux checkout and the integrated journey still needed separate evidence at that review.
