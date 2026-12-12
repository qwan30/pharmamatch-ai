# 06. OpenClaw-Inspired CI/CD & DevOps Blueprint

## 1. Executive Summary & Design Principles

PharmaMatch AI uses a hardened, progressive CI/CD and DevOps architecture adapted from production patterns observed in `openclaw/openclaw` (`measured` from `openclaw/openclaw/main/.github/workflows/ci.yml`) and bound to [spec (5).md](../spec%20(5).md) sections 18, 19, and 20 (`ADR-0002`, `ADR-0006`, `ADR-0009`, `ADR-0010`, `ADR-0011`).

Four operational principles govern every workflow and script in this repository:

1. **Progressive CI Activation Tied to Runnable Checks (`measured` locally; hosted green requires same-revision GitHub Actions pass):** On Day 0 (before `WP01` creates application code), [ci.yml](../../.github/workflows/ci.yml) runs `preflight`, `plan-and-workflow-gate`, `secret-and-sca-scan`, and `ci-verdict`, while unbuilt service stripes skip gracefully. Never claim green CI from local validation alone; require a passing hosted GitHub Actions `ci-verdict` run on the exact same commit revision, and verify the Trivy lockfile scanner on a lockfile-bearing fixture as soon as `WP01` commits lockfiles. [preflight.py](../../scripts/ci/preflight.py) activates service, E2E, evaluation (`has_eval_data` vs `has_eval_smoke` vs `has_eval_full`), and `verify-pharmamatch` stripes only when their actual runnable scripts and `Makefile` targets exist, and fails closed (`exit 1`) if a required runner is deleted after activation.
2. **Fail-Closed Release, Evaluation Evidence & Trust Discipline (`measured` locally):** `deploy.yml` runs `preflight.py --strict-release` (requiring non-empty core manifests plus runnable lockfiles, E2E, full M09 eval, full 8-journey `verify-pharmamatch`, and fault suites; empty placeholder files fail closed) AND validates real-model held-out evaluation evidence bound to the candidate commit via [release_gate.py](../../scripts/ci/release_gate.py). On `pull_request` events, `_compute_trust()` fails closed: empty `PR_HEAD_REPO` (deleted fork repository where `pull_request.head.repo` is `null`) or cross-repo PRs are classified as `candidate_trust=fork` (`cache_mode=readonly`, `cache_write_allowed=false`, `MODEL_MODE=stub`).
3. **Zero-Trust GitHub Actions Security Hardening (`measured` locally, enforced by CI Gate 1):** Every workflow enforces top-level `permissions: { contents: read }`, narrow job-level permissions, explicit `concurrency`, positive integer `timeout-minutes` on every job, full 40-character immutable commit SHA pinning on every external `uses:` reference, zero untrusted `${{ github.event.* }}` / `${{ inputs.* }}` interpolation inside `run:` blocks, quoted `"on":` YAML keys, release-tag exclusion for milestone/pre-release tags (`!v*-*`), and silent-skip-proof verdict aggregators (`ci-verdict`, `eval-summary`, `factory-verdict`).
4. **Decoupled Delivery Axes (`target` per spec section 19.5):** Container images across all 10 isolated services (promoted via a verified 10-service staging release manifest, never a single shared digest), database expand-contract migrations, Qdrant index generations, and calibrated matching policies (`MATCH_POLICY_VERSION`, `CALIBRATED_AUTO_ENABLED=false`) promote and roll back independently.

### 1.1 Action Pinning Policy (Immutable 40-Character Commit SHAs)

- **Verified Full-SHA Pinning (`measured`, `ADR-0002`):** Every third-party action across all 4 workflows in `.github/workflows/*.yml` is pinned to its upstream-resolved 40-character commit SHA with an inline release tag comment (resolved directly against GitHub upstream via `git ls-remote`, including `aquasecurity/trivy-action@ed142fd0673e97e23eac54620cfb913e5ce36c25 # v0.36.0`, remediating the broken `0.28.0` tag reference and post-March-2026 tag compromise guidance). Container/scanner images remain pinned to explicit versions (`ghcr.io/google/osv-scanner:v1.9.2`, `minio/minio:RELEASE.2025-02-07T23-21-09Z`, `postgres:16.6-alpine`, `redis:7.4-alpine`, `qdrant/qdrant:v1.13.4`).
- **Structural Enforcement (`measured`):** Gate 1 in [verify_plan_and_cicd.py](../../scripts/ci/verify_plan_and_cicd.py) rejects any external `uses:` step not pinned to a 40-character lowercase hex commit SHA (`@[0-9a-f]{40}`). Weekly `.github/dependabot.yml` updates rotate pinned SHAs cleanly via PRs.
- **Hosted Verification Rule (`target`):** Because GitHub Actions resolves every `uses:` reference at job setup before evaluating step `if:` conditions, any workflow edit requires a passing hosted `ci-verdict` run on the exact revision before claiming green CI, plus a lockfile-fixture scan test once `WP01` introduces `go.sum`, `uv.lock`, or `pnpm-lock.yaml`.

---

## 2. OpenClaw Pattern Adaptation Matrix

Each CI control below maps a `measured` mechanism from `openclaw/openclaw/main/.github/workflows/ci.yml` to its concrete PharmaMatch AI implementation.

| OpenClaw Pattern (`measured`) | Why It Matters | PharmaMatch AI Implementation (`measured` in repo) |
|---|---|---|
| Draft-aware PR triggers (`opened`, `reopened`, `synchronize`, `ready_for_review`, `converted_to_draft`) | Cancels superseded active PR CI when converted to draft without launching a duplicate full run | [ci.yml](../../.github/workflows/ci.yml) triggers on all 5 PR event types; `preflight.py --event-action converted_to_draft` short-circuits all `run_*` lanes to `false` (`short_circuit_reason=converted_to_draft`) and `ci-verdict` exits `0` |
| Paired `main` parity concurrency slots (`main-a` / `main-b`) + `github.run_id` isolation for `schedule`/`workflow_dispatch` | Consecutive merges to `main` coalesce into two non-starving lanes without cancelling in-flight main verification | [ci.yml](../../.github/workflows/ci.yml) computes `a`/`b` parity from the last digit of `github.run_number` with `cancel-in-progress: false` on `main` |
| Jittered cron schedules (`cron: "23 * * * *"`) | Avoids `:00` GitHub Actions thundering-herd queueing delays | `ci.yml` (`23 2 * * *`), `evaluation.yml` (`41 3 * * 0`), `verification-factory.yml` (`17 4 * * 1`) |
| Single `preflight` router emitting `docs_only`, `run_*`, `candidate_trust`, `cache_mode`, `cache_write_allowed` | Prevents broken branch protection on doc PRs and blocks cache poisoning from untrusted or deleted forks | [preflight.py](../../scripts/ci/preflight.py) computes workspace manifests, fail-safe git diff scope (`new_branch_push` on zero-SHA push, `initial_unborn_head`), and fail-closed trust classification |
| Zero `${{ inputs.* }}` or `${{ github.event.* }}` inside `run:` shell scripts (zizmor hardening) | Eliminates command injection via PR titles, branch names, or manual dispatch payloads | All 4 workflows pass dynamic values strictly via `env:`, validate `target_ref` before SHA-pinned `actions/checkout`, and propagate `checkout_ref` consistently; enforced by Gate 1 in [verify_plan_and_cicd.py](../../scripts/ci/verify_plan_and_cicd.py) |
| Top-level `permissions: { contents: read }` with minimal job overrides | Limits blast radius if a build step or dependency is compromised | All 4 workflows declare top-level `contents: read`; `pull-requests: read` sits only on `preflight` and `secret-and-sca-scan` (for Gitleaks PR scanning); `id-token: write`, `packages: write`, and `attestations: write` exist strictly on build/deploy jobs in [deploy.yml](../../.github/workflows/deploy.yml) |
| Silent-skip-proof verdict aggregators | Prevents a broken `if:` expression or missing dependency from silently turning a required lane green via `skipped` | `ci-verdict`, `eval-summary`, and `factory-verdict` compare every lane's actual result against its scheduled `RUN_*` / `HAS_*` flag and fail if any scheduled lane returns `skipped`, `failure`, or `cancelled` |
| `FORCE_JAVASCRIPT_ACTIONS_TO_NODE24: "true"` + PyYAML `"on":` quoting | Prevents floating runtime drift and YAML 1.1 boolean `True` parsing of unquoted `on:` | Enabled across all 4 workflows and verified deterministically by Gate 1 |

---

## 3. Four-Workflow System Architecture

PharmaMatch AI splits automation across four purpose-built workflows rather than one monolithic pipeline, separating fast PR feedback (`ci.yml`), budgeted statistical AI evaluation (`evaluation.yml`), supply-chain attested releases (`deploy.yml`), and Poteto Layer 03 runtime verification (`verification-factory.yml`).

```mermaid
flowchart TD
    TriggerPR["PR / Push main / Daily 02:23 UTC"] --> Preflight["ci.yml: preflight (preflight.py + ref validation)"]
    Preflight --> PlanGate["plan-and-workflow-gate (7-gate validator)"]
    Preflight --> SecScan["secret-and-sca-scan (Gitleaks + OSV-Scanner + Trivy FS)"]
    Preflight --> Contracts["contracts-and-parity (OpenAPI + Go/Py vectors)"]
    Preflight --> GoStripe["core-go (gofmt, vet, -race)"]
    Preflight --> PyStripe["ai-python (ruff, pyright, pytest stub)"]
    Preflight --> WebStripe["web-node (pnpm lint, token guard, tsc, build)"]

    Contracts --> Integration["integration-stack (Postgres RLS, Redis, Qdrant, MinIO)"]
    GoStripe --> Integration
    PyStripe --> Integration

    Integration --> E2E["e2e-and-eval-smoke (Compose + Playwright + stub eval)"]
    WebStripe --> E2E

    PlanGate --> Verdict["ci-verdict (Required Check + Silent-Skip Proof)"]
    SecScan --> Verdict
    Contracts --> Verdict
    GoStripe --> Verdict
    PyStripe --> Verdict
    WebStripe --> Verdict
    Integration --> Verdict
    E2E --> Verdict

    TriggerEval["Manual Dispatch / Weekly Sun 03:41 UTC"] --> EvalWF["evaluation.yml (Offline Stub or ai-eval Real Gate)"]
    EvalWF --> Clopper["Clopper-Pearson 95% LCB >= 99.5% & 0 Unsafe Auto"]

    TriggerFactory["Manual Dispatch / Weekly Mon 04:17 UTC"] --> FactoryWF["verification-factory.yml"]
    FactoryWF --> LoopA["Loop A: Plan & CI/CD Self-Check"]
    FactoryWF --> LoopB["Loop B: verify-pharmamatch + Faults + Security"]

    TriggerTag["Approved Tag vX.Y.Z (!v*-*) / Manual Release"] --> DeployGate["deploy.yml: release-readiness-gate (--strict-release + H5 Eval Gate)"]
    DeployGate --> BuildAttest["build-and-attest-images (10 Services: WIF + Login + SBOM + Trivy SHA + SLSA)"]
    BuildAttest --> Staging["deploy-staging (Terraform + 10 Digests + Migrate + Smoke + staging-release-manifest.json)"]
    Staging --> ProdDemo["promote-production-demo (Manual Approval + Verified Manifest + Service-by-Service Render Check)"]
```

---

## 4. Detailed Workflow Specifications

### 4.1 Continuous Integration: [ci.yml](../../.github/workflows/ci.yml)

| Job | Timeout | Permissions | Activation Condition | Purpose & Coverage |
|---|---:|---|---|---|
| `preflight` | 10 min | `contents: read`, `actions: read`, `pull-requests: read` | Always | Validates `target_ref` before checkout, checks out `checkout_ref`, runs [preflight.py](../../scripts/ci/preflight.py) with `--event-action`, outputs manifest/lane/trust flags |
| `plan-and-workflow-gate` | 10 min | Inherited `contents: read` | `run_plan_ci_gate == 'true'` (false on `converted_to_draft`) | Executes 7-gate [verify_plan_and_cicd.py](../../scripts/ci/verify_plan_and_cicd.py) and uploads `artifacts/ci/plan-verification-report.json` |
| `secret-and-sca-scan` | 15 min | `contents: read`, `pull-requests: read` | `short_circuit_reason != 'converted_to_draft'` | Gitleaks git history scan + lockfile-gated `ghcr.io/google/osv-scanner:v1.9.2` + SHA-pinned Trivy FS (`v0.36.0`) CVE gate (`CRITICAL,HIGH`) |
| `contracts-and-parity` | 15 min | Inherited `contents: read` | `run_contracts == 'true'` (`WP01+`) | Verifies `make generate` has zero diff in `contracts/generated`; guards Go/Python setup and `make test-contract` parity on `has_core_go` / `has_ai_python` |
| `core-go` | 20 min | Inherited `contents: read` | `run_core_go == 'true'` (`WP01+`) | `gofmt -l`, `go vet`, `go test -race -count=1 ./...` |
| `ai-python` | 25 min | Inherited `contents: read` | `run_ai_python == 'true'` (`WP01+`) | SHA-pinned `astral-sh/setup-uv` (`v4`), `uv sync --frozen --dev`, `ruff check`, `ruff format --check`, `pyright`, `pytest` (`MODEL_MODE=stub`) |
| `web-node` | 20 min | Inherited `contents: read` | `run_web_node == 'true'` (`WP01+`) | SHA-pinned `pnpm/action-setup` (`v4`), `pnpm install --frozen-lockfile`, `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build` |
| `integration-stack` | 30 min | Inherited `contents: read` | `run_integration == 'true'` (`WP01+`) | Pinned `postgres:16.6-alpine`, `redis:7.4-alpine`, `qdrant/qdrant:v1.13.4`, and `minio/minio:RELEASE.2025-02-07T23-21-09Z`; guarded Go/uv setup; runs `make migrate`, `make test-integration`, `make test-security` (`AT-01`, `AT-31`, `AT-32`, `AT-39`) |
| `e2e-and-eval-smoke` | 30 min | Inherited `contents: read` | `run_e2e` or `run_eval_smoke` (`WP04+`) | Sets up Python/uv + Node/pnpm + Playwright Chromium; boots Compose stack (`make up`, `make migrate`, `make seed`) with `if: always()` `make down`; runs stub eval smoke and Playwright E2E |
| `ci-verdict` | 5 min | Inherited `contents: read` | `if: always()` | Single required branch-protection check; enforces `success` on every lane whose `RUN_*` flag is `true` (rejecting silent skips) and exits `0` on `converted_to_draft` short-circuit |

**Fork PR Security Boundary:** When `preflight` detects a cross-repository PR (`PR_HEAD_REPO != GITHUB_REPOSITORY`) or a deleted fork (`PR_HEAD_REPO == ""`), it fails closed with `candidate_trust=fork`, `cache_mode=readonly`, and `cache_write_allowed=false`. `ci.yml` binds zero external LLM/cloud secrets and locks `MODEL_MODE=stub`, preventing secret exfiltration or cache poisoning (`spec (5).md` sections 16.4 and 19.1).

### 4.2 AI Evaluation & Calibration Gate: [evaluation.yml](../../.github/workflows/evaluation.yml)

Implements Module `M09` (`spec (5).md` sections 16.2 to 16.5; cross-referenced in [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md)):

- **Triggers:** Manual `workflow_dispatch` with typed allowlisted inputs (`eval_suite`, `split`, `config`, `model_mode`, `release_candidate`, `max_token_budget`) plus weekly Sunday `03:41 UTC` scheduled regression check.
- **Release-Eligibility Guard (`H5`):** When `release_candidate=true` or `config=release`, `eval-preflight` fails closed unless `model_mode=real`, `split=test`, and `eval_suite=all`. Non-release runs (`stub`, `smoke`, or `validation` split) are explicitly marked `release_eligible=false` and cannot certify deployment promotion.
- **Two Isolated Lanes:**
  1. `offline-deterministic-eval` (`MODEL_MODE=stub`, timeout 45 min, non-release): Zero API spend, checks dataset manifest hashes, exact/retrieval baselines, and schema/evidence invariants. Requires runnable `has_eval_smoke` (for `smoke` on `validation`) or `has_eval_full` (for full suites).
  2. `real-provider-eval-gate` (`MODEL_MODE=real`, timeout 90 min, `environment: ai-eval`): Protected by manual reviewer approval; enforces numeric `AI_DAILY_TOKEN_LIMIT` (`1000..500000`), evaluates held-out `test` split against all mandatory M09 gates and calibrated-subset Clopper-Pearson 95% LCB (`>= 99.5%`), and validates `artifacts/eval/release-evidence.json` via `scripts/ci/release_gate.py validate-eval` whenever `release_eligible=true`.
- **Silent-Skip-Proof Verdict (`eval-summary`):** Checks `required_eval_ready` (`has_eval_smoke` or `has_eval_full` per requested scope) and fails closed if `release_eligible=true` is requested before the full evaluation harness is runnable, or if the scheduled mode job finishes with `skipped` instead of `success`. Before `WP11` ships the runnable harness, non-release runs report honestly without fabricating metrics (`AT-38`).

### 4.3 Supply-Chain Build, Attestation & Deployment: [deploy.yml](../../.github/workflows/deploy.yml)

Implements `spec (5).md` sections 19.2, 19.3, and 19.5 (`ADR-0006`, `ADR-0010`):

1. **`release-readiness-gate` (10 min, `permissions: contents: read, actions: read`):** Enforces strict release tag separation (`push.tags: ["v*.*.*", "!v*-*"]` plus regex `^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$` so portfolio milestone tags like `milestone/ai-core` or pre-release suffixes like `v0.5.0-ai-core` can never start deployment). Resolves immutable workflow run artifacts rather than reading gitignored files from checkout: when building/deploying staging (`skip_build=false`), resolves `eval_run_id` (supplied or auto-discovered as the latest successful `evaluation.yml` run for `github.sha`), downloads `eval-real-artifacts` via `actions/download-artifact` (`run-id:` + `github-token:`), and validates `artifacts/eval/release-evidence.json` with `release_gate.py validate-eval --expected-commit "${GITHUB_SHA}"`; when promoting directly to `production-demo` (`target_env=production-demo` and `staging_run_id != ""`), downloads `staging-release-manifest` from `staging_run_id` and validates it with `release_gate.py validate-manifest --expected-commit "${GITHUB_SHA}"`. Executes `preflight.py --strict-release` and `verify_plan_and_cicd.py`.
2. **`build-and-attest-images` (45 min, matrix of all 10 runtime services):** Builds `web`, `core-api`, `core-dispatcher`, `ai-api`, `worker-scan`, `worker-ocr`, `worker-extract`, `worker-match`, `worker-index`, and `worker-general` so heavy OCR/embedding/reranker weights stay isolated per worker pool (`ADR-0006`). Authenticates via SHA-pinned `google-github-actions/auth` (`token_format: access_token`) -> `docker/login-action` -> `docker/build-push-action` (`sbom: true`, `provenance: mode=max`) -> `aquasecurity/trivy-action@ed142fd0673e97e23eac54620cfb913e5ce36c25` (`v0.36.0`, `CRITICAL,HIGH` exit `1`) -> `actions/attest-build-provenance`. In `skip_cloud_apply=true` dry-run mode, uses safe `local/pharmamatch-<svc>:dry-run` tags without crashing on empty registry vars or unpushed digests.
3. **`deploy-staging` (30 min, `environment: staging`):** Installs Terraform via SHA-pinned `hashicorp/setup-terraform` and downloads both the 10 current-run `release-digest-*` artifacts and the resolved `eval-real-artifacts` run artifact. In dry-run mode, runs `terraform init -backend=false` and `terraform validate`. In cloud apply mode, fetches credentials via WIF, plans Terraform, injects all 10 `@sha256` digests into `infra/k8s/overlays/staging`, executes one-shot advisory-locked migration Job `pharmamatch-migrate`, verifies `kubectl rollout status` across all 10 deployments, runs `make smoke`, and then builds and uploads the verified 10-service `staging-release-manifest.json` (`release_gate.py build-manifest` + `validate-manifest`) binding `commit_sha`, all 10 per-service repositories and digests, provenance/Trivy flags, staging smoke status, and H5 evaluation evidence.
4. **`promote-production-demo` (25 min, `environment: production-demo`):** Protected by human reviewer approval. Never accepts a single shared digest across services. Downloads the immutable verified 10-service `staging-release-manifest` artifact (from the current run's `deploy-staging`, or from `resolved_staging_run_id` via `actions/download-artifact` when `skip_build=true`), validates it with `release_gate.py validate-manifest` (rejecting missing, extra, null/non-dict, unsmoked, or substituted entries before migration), emits exact per-service `kustomize edit set image` pairs, renders `infra/k8s/overlays/production-demo`, compares EVERY rendered production Deployment image service-by-service against the staging manifest (`release_gate.py verify-rendered`) BEFORE applying migrations or Kubernetes manifests, verifies all 10 rollouts, and runs `make smoke`.

### 4.4 Verification Factory & Re-Check Loop: [verification-factory.yml](../../.github/workflows/verification-factory.yml)

Implements the Poteto Layer 03 autonomous verification loop defined in [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md):

- **Loop A (`loop-a-plan-and-cicd-recheck`, 10 min):** Active from Day 0; runs [verify_plan_and_cicd.py](../../scripts/ci/verify_plan_and_cicd.py) and publishes `artifacts/ci/plan-verification-report.json`.
- **Loop B Feature Map (`loop-b-feature-map-verify`, 45 min):** Activates only when the runnable `verify-pharmamatch` harness exists (`SKILL.md`, `package.json` with `scripts.verify`, `scripts/verify.ts`, `manifest.json` with enabled feature names and matching `scopes`, and `Makefile` `up`/`migrate`/`seed`/`down` targets, never on `SKILL.md` alone) alongside `apps/web/package.json`. Installs `.agents/skills/verify-pharmamatch` dependencies (`pnpm install --frozen-lockfile`) and Playwright Chromium (`pnpm exec playwright install --with-deps chromium`), boots Compose, and runs `verify --enabled` when `verify_skill_full_ready != 'true'` (or `verify all` once all 8 journeys land). Tears down cleanly (`if: always()`) and uploads `artifacts/verify/`.
- **Loop B Fault & Security (`loop-b-fault-and-formal-check`, 40 min):** Activates when `has_fault_suite` (fault files + `Makefile` `test-faults`/`test-security`/`up`/`migrate`/`seed`/`down`), `has_core_go`, and `has_ai_python` are present; installs Go + Python + `uv`, boots Compose, runs `make test-faults` (`AT-31`, `AT-32`, `AT-34`) and `make test-security` (`AT-01`, `AT-30`, `AT-35`, `AT-36`), and tears down (`if: always()`).
- **Silent-Skip-Proof Verdict (`factory-verdict`):** Computes expected Loop B activation from `HAS_VERIFY_SKILL`, `HAS_WEB_NODE`, `HAS_FAULT_SUITE`, `HAS_CORE_GO`, `HAS_AI_PYTHON`, and `MODE_SELECTED`, failing if any expected Loop B lane returns `skipped`, `failure`, or `cancelled`.

---

## 5. Deterministic CI Tooling & Governance Files

### 5.1 Progressive Preflight Router & Release Gate: [preflight.py](../../scripts/ci/preflight.py) & [release_gate.py](../../scripts/ci/release_gate.py)

- **Runtime:** Python 3.9+ (`preflight.py` stdlib-only; `release_gate.py` stdlib + `PyYAML`, `UTF-8` stdio configured for Windows and Linux parity).
- **Runnable Activation State Machine (`M3`):** Distinguishes `has_eval_data` (manifests only, e.g. `WP02`), `has_eval_smoke` (`datasets/manifests` + `services/ai/pyproject.toml` + `evaluation/configs/smoke.*` + `evaluation/scripts/run_eval.py` + `Makefile` `eval` target), and `has_eval_full` (`has_eval_smoke` + `evaluation/configs/release.*` + `datasets/manifests/frozen-test.sha256` + `Makefile` `dataset` target). Applies the identical rule to `verify-pharmamatch` (`has_verify_skill_doc` vs runnable `has_verify_skill` vs `verify_skill_full_ready`). If an activated runner or required `Makefile` target is subsequently deleted, `preflight.py` records `activation_errors` and exits `1` (fail closed) instead of silently skipping checks.
- **Graceful & Fail-Safe Git Handling:** Handles initial repositories with zero commits (`initial_unborn_head`), multi-commit new branch pushes (`base_ref == 000...000` -> `new_branch_push`, fail-safe full scope), shallow clones (`two_dot_diff`), and renamed/Unicode working-tree paths via `git -c core.quotePath=false status --porcelain -uall`.
- **CLI Contract:**
  - `python scripts/ci/preflight.py --repo-root .` -> prints structured JSON, exits `0` on Day 0 (exits `1` if any `activation_errors` exist).
  - `python scripts/ci/preflight.py --repo-root . --strict-release` -> exits `1` until all 5 non-empty core manifests PLUS lockfiles, runnable E2E, full M09 eval, full 8-journey `verify-pharmamatch`, and runnable fault suites exist.
  - `python scripts/ci/release_gate.py {validate-eval,build-manifest,validate-manifest,emit-kustomize-args,verify-rendered,self-test}` -> enforces H5 AI evaluation release verdicts, M2 calibrated-subset Clopper-Pearson bounds, and H6 10-service staging manifest promotion and rendered K8s image verification.
  - `--event-action converted_to_draft` (on `pull_request`) -> short-circuits all `run_*` flags to `false` and emits `short_circuit_reason=converted_to_draft`.
  - `--github-output <path>` -> appends scalar outputs (`true`/`false`/strings) for GitHub Actions job conditions.

### 5.2 Deterministic 7-Gate Validator: [verify_plan_and_cicd.py](../../scripts/ci/verify_plan_and_cicd.py)

Runs locally and in CI (`plan-and-workflow-gate` and `verification-factory.yml`) and writes structured JSON to `artifacts/ci/plan-verification-report.json`:

| Gate | Name | What It Deterministically Verifies |
|---|---|---|
| 1 | Workflow YAML & Security Gate | Valid YAML across `.github/workflows/*.yml`, quoted `"on":`, top-level `permissions.contents == read`, `concurrency.group`, positive integer `timeout-minutes` on every job, full 40-char commit SHA pinning (`@[0-9a-f]{40}`) on every external `uses:` step, `deploy.yml` `!v*-*` milestone tag exclusion, zero untrusted `${{ github.event.* }}` / `${{ inputs.* }}` inside `run:`, acyclic `needs:` DAG, `release_gate.py` present, plus valid `.github/dependabot.yml` and non-empty `.github/CODEOWNERS` |
| 2 | Preflight & Release Gate Self-Test | Normal `preflight.py` exits `0`; `--strict-release` fails closed on Day-0 repo, empty workspace, AND 5-placeholder-only workspace; verifies M3 eval states (`data-only`, `smoke-runnable`, `full-ready`, deleted-runner fail-closed), M3 verify-skill states (`doc-only`, `partial-wp01`, deleted-runner fail-closed), fork/deleted-fork/same-repo PR trust, `converted_to_draft` short-circuit, `--github-output`, and `release_gate.py self-test` (all 4 H5 cases, M2 pooled-vs-calibrated trap, H6 10-service manifest and rendered YAML checks) |
| 3 | Plan Completeness, Mermaid & Links | All 10 required `docs/plan/*.md` files exist and are non-empty; every Mermaid block uses only supported headers, contains zero disallowed HTML tags (`br`, `div`, `span`, `b`, `i`), and quotes parentheses inside `[...]` node labels; every relative Markdown link (CommonMark balanced-paren parser) resolves to an existing file |
| 4 | Authoritative Traceability Matrix | Excludes review/audit reports (`08`, `09`) from coverage counting and validates authoritative mapping tables directly: `AT-01..AT-40` table rows and `WP01..WP12` sections in `03`, `INV-01..14` rows in `00`/`03`/`05`, `M01..M10`+`X01` and `ADR-0001..12` rows in `00`/`02`, `Layer 01..05` in `02`, `verify-pharmamatch` in `04`, and all 18 JD keywords in `01` |
| 5 | Privacy, Brand & Secret Hygiene Gate | Scans `docs/plan/**`, `.github/**`, `scripts/**`, root `.gitignore`, and root `*.md` using generic structural leak regexes (internal `.vn` hosts, provider API keys, PATs, PEM private key headers) plus optional local/CI-secret runtime denylist via `PRIVACY_DENYLIST_PATH` (zero private literals committed to public git history) |
| 6 | Original User Files SHA256 Integrity | Verifies `docs/spec (5).md`, `docs/design (2).md`, `docs/Buymed_Applied_AI_Engineer_JD.md`, and the root BuyOps `.jpg` reference image byte-for-byte against trusted SHA256 digests in [original-inputs.sha256](../../scripts/ci/original-inputs.sha256) |
| 7 | Anti-Slop Script, Workflow & Dash Hygiene | Confirms zero banned slop comment markers across `scripts/ci/**` and `.github/**`, and zero em-dashes (`U+2014`) or en-dashes (`U+2013`) across `docs/plan/*.md` |

### 5.3 Dependency Hygiene & Ownership: [dependabot.yml](../../.github/dependabot.yml) & [CODEOWNERS](../../.github/CODEOWNERS)

- **Day-0 Dependabot:** Monitors `github-actions` weekly (Monday 04:00 `Asia/Ho_Chi_Minh`) with grouped minor/patch updates so Dependabot emits zero missing-directory warnings before `WP01`.
- **WP01 Dependabot Expansion (`target`):** When `WP01` commits service manifests, extend `.github/dependabot.yml` with `gomod` (`/services/core`), `uv` (`/services/ai`), `npm` (`/apps/web`), `docker` (`/infra/docker`), and `terraform` (`/infra/terraform`) using identical weekly grouped PR policies.
- **CODEOWNERS (Solo vs Team Policy, `M6`):** Routes high-risk governance paths (`/.github/`, `/scripts/ci/`, `/contracts/`, `/db/migrations/`, core auth/money/inventory packages, AI prompts/matching rules, frozen datasets, Terraform/K8s, and `verify-pharmamatch`) to `@qwan30` while operating as a solo-owned portfolio repository. Because GitHub blocks PR authors from approving their own PRs, do NOT enable mandatory Code Owner approval on `main` until a second eligible reviewer or GitHub team is added to every governed path (see §6.1).

---

## 6. GitHub Repository Governance & Branch Protection

### 6.1 `main` Branch Ruleset Configuration (`target`)

Configure GitHub Rulesets on `refs/heads/main` according to the active maintainer count so branch protection never deadlocks merges:

- **Solo Maintainer Policy (Active while only `@qwan30` has write access):**
  1. **Require pull requests for traceability** (or audited PR workflow) WITHOUT enabling "Require approval from Code Owners" or blocking self-authored PRs on a 1-person approval rule (GitHub forbids self-approval).
  2. **Require status checks to pass before merging:** Require **only** `ci-verdict` (do NOT list conditional jobs such as `core-go` or `web-node` individually as required checks, or GitHub will permanently block doc-only and single-service PRs waiting on `skipped` jobs).
  3. **Require branches to be up to date** before merging on `main`, **block force pushes and branch deletion**, and attach clean-context independent agent review evidence (`interrogate`) to every WP PR.
- **Team / Multi-Maintainer Ruleset (Required before enabling Code Owner enforcement):**
  1. Assign a **second eligible reviewer or review team** to every governed path in `.github/CODEOWNERS` (e.g. `@qwan30 @<second-reviewer>`).
  2. Enable **Minimum 1 approving review**, **Dismiss stale approvals on new pushes**, **Require review from Code Owners**, and **Require conversation resolution before merge**.
  3. **Verification gate before enforcement:** Open an owner-authored test PR and prove the second eligible reviewer can satisfy the ruleset cleanly before locking `main`.

### 6.2 GitHub Environments & Secret Isolation (`target`)

| Environment | Protection Rules | Deployment Branches / Tags | Scoped Variables & Secrets |
|---|---|---|---|
| `ai-eval` | Required manual reviewer (1+); wait timer optional | `main` only (fork PRs strictly excluded) | `OPENAI_API_KEY`, `GEMINI_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, var `LANGFUSE_HOST` |
| `staging` | Protected branch/tag deployment + H5 real-model eval gate | `main` and approved release tags `vX.Y.Z` (`!v*-*`; excludes `milestone/*`) | Vars `GCP_WIF_PROVIDER`, `GCP_BUILD_SERVICE_ACCOUNT`, `GCP_DEPLOY_SERVICE_ACCOUNT`, `GCP_ARTIFACT_REGISTRY`, `GKE_CLUSTER_NAME`, `GCP_REGION` (zero static GCP keys) |
| `production-demo` | Required manual reviewer (1+) + verified 10-service `staging-release-manifest.json` + service-by-service rendered image check | Approved release tags `vX.Y.Z` (`!v*-*`) / `main` | Separate least-privilege `GCP_DEPLOY_SERVICE_ACCOUNT` scoped strictly to production-demo namespace and Cloud SQL migration role |

---

## 7. GCP Topology & Workload Identity Federation (`ADR-0010`)

Per [spec (5).md](../spec%20(5).md) sections 19.2 and 19.3, GKE is the default cloud runtime because `core-dispatcher` and the 6 isolated Celery worker pools (`worker-scan`, `worker-ocr`, `worker-extract`, `worker-match`, `worker-index`, `worker-general`) require durable lifecycle control, per-stage memory isolation, and graceful shutdown/lease fencing.

```mermaid
flowchart LR
    GHA["GitHub Actions (deploy.yml OIDC JWT)"] --> WIF["GCP Workload Identity Federation Pool"]
    WIF --> AR["Artifact Registry (10 Immutable @sha256 Images + SBOM)"]
    WIF --> GKE["GKE Private Cluster (1 Region)"]

    Internet["HTTPS Client (Portfolio Demo)"] --> LB["Cloud HTTPS Load Balancer + TLS"]
    LB --> Web["Next.js Web BFF (apps/web)"]
    LB --> CoreAPI["Go Core API (services/core/cmd/api)"]

    subgraph PrivateVPC["Private VPC (No Public DB/AI/Vector Ports)"]
        CoreAPI --> CoreDisp["Go Core Dispatcher (Row Locks / Fence)"]
        CoreAPI --> CloudSQL["Cloud SQL PostgreSQL 16 (Private IP + RLS + PITR)"]
        CoreDisp --> CloudSQL
        CoreDisp --> RedisBroker["Redis Broker (Celery Queues)"]
        CoreAPI --> RedisCache["Redis Cache (Tenant-Scoped TTL)"]
        CoreAPI --> GCS["GCS Private Bucket (Quarantine + Clean Artifacts)"]
        CoreAPI --> AIAPI["FastAPI AI Service (Internal Only)"]
        RedisBroker --> Workers["6 Isolated Celery Worker Pools (Scan/OCR/Extract/Match/Index/General)"]
        AIAPI --> Qdrant["Private Qdrant (Persistent Volume)"]
        Workers --> Qdrant
        Workers --> GCS
        Workers --> CoreAPI
    end

    SM["GCP Secret Manager (WIF Bound)"] -.-> CoreAPI
    SM -.-> AIAPI
    SM -.-> Workers
    AIAPI --> Providers["External LLM Providers (Redacted + Daily Budget Cap)"]
    GKE --> Obs["OTel Collector -> Prometheus / Grafana / Langfuse"]
```

### 7.1 Cost-Controlled Portfolio Demo Option & Cloud Run Gate

- **Default Production-Oriented Profile (`target`):** Regional GKE with HPA on CPU and queue-age metrics, Pod Disruption Budgets, NetworkPolicies isolating `services/ai` from direct PostgreSQL connectivity, and Cloud SQL automated backups/PITR.
- **Budget-Limited Portfolio Demo Profile (`target` per spec section 19.3):** Single-zone/single-node GKE Autopilot or small node pool with Terraform budget alerts, `DEMO_MODE=true`, `AI_DAILY_TOKEN_LIMIT=100000`, and an explicit `terraform destroy` teardown workflow that preserves backup buckets only when opted in (explicitly documented as non-HA).
- **Cloud Run Alternative Gate:** Cloud Run may host request-driven `web` and `core-api` (or Cloud Run Worker Pools for background consumers) only if recorded in `ADR-0010` with verified crash recovery, lease fencing (`AT-31`, `AT-32`), and latency benchmarks. Never run perpetual Celery loops inside scale-to-zero HTTP request handlers.

---

## 8. Expand-Contract Migrations, Backup/Restore & Rollback Strategy

### 8.1 Expand-Contract Schema Lifecycle (`spec (5).md` section 19.5)

Database migrations never run automatically from application container startup in cloud environments. Every schema change executes through a dedicated one-shot Kubernetes Job (`pharmamatch-migrate`) acquiring a PostgreSQL transaction advisory lock:

1. **Expand (Release N):** Add nullable columns, new tables, or additive indexes compatible with both Release N-1 and Release N binaries. Verify idempotent `make migrate` and RLS policy enforcement (`FORCE ROW LEVEL SECURITY`).
2. **Backfill & Dual-Read/Dual-Write (Release N):** Populate new columns in bounded batches; keep existing read paths valid until rollout completes.
3. **Contract (Release N+1):** Drop obsolete columns/constraints only after Release N-1 pods have fully drained and soak verification passes.

### 8.2 Rollback Decision Matrix & Runbook Pointers

| Failure Domain | Safe Rollback Mechanism | Hard Constraint | Runbook Path (`WP12`, `spec.md` section 18.4) |
|---|---|---|---|
| Web / Go / AI code regression (schema-compatible) | Re-apply previous verified `@sha256` image digest via Kustomize overlay (`kustomize edit set image`) | Never run destructive down-migration automatically against live data | `docs/runbooks/01-worker-crash-restart.md` |
| External LLM provider outage or 429 storm | Trip circuit breaker, pause LLM-dependent jobs, preserve exact-match and transactional flows | Never fabricate model outputs or weaken identity gates (`INV-01`, `AT-33`) | `docs/runbooks/02-provider-outage-rate-limit.md` |
| Stale or corrupt Qdrant index generation | Disable calibrated auto (`CALIBRATED_AUTO_ENABLED=false`), switch pointer back to previous verified index generation (`AT-34`) | Exact verified identifier path remains operational | `docs/runbooks/03-index-stale-corrupt.md` |
| Suspected unsafe auto-match | Set `CALIBRATED_AUTO_ENABLED=false`, quarantine unconsumed rows, preserve audit evidence, re-run M09 eval | Never silently mutate committed orders (`INV-05`, `INV-14`) | `docs/runbooks/05-suspected-incorrect-auto-match.md` |
| Database / object disaster recovery (`AT-37`) | Restore Cloud SQL PITR + GCS objects into isolated target, verify SHA256 checksums, rebuild Qdrant index, replay durable outbox, run smoke (`scripts/restore/drill.sh`) | Demo target: `RPO <= 24h`, `RTO <= 4h`; prove via scheduled restore drill | `docs/runbooks/07-backup-restore.md` |

Additional incident runbooks required by `WP12`: `docs/runbooks/04-db-redis-outage.md` and `docs/runbooks/06-suspected-data-exposure.md`.

---

## 9. Traceability & Cross-Document Map

| Artifact / Concern | Spec & Plan Traceability |
|---|---|
| Monorepo CI stripes & Poteto Layer 02 static guardrails | [02-poteto-agentic-architecture.md](./02-poteto-agentic-architecture.md), `WP01`, `ADR-0001`, `ADR-0002`, `Layer 02` |
| Progressive WP01-WP12 worktree delivery & gates | [03-work-packages-execution-roadmap.md](./03-work-packages-execution-roadmap.md), `WP01`, `WP11`, `WP12`, `M08`, `M10`, `X01` |
| Closed-loop Loop A/B verification, fault injection & M09 statistical gate | [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md), `M09`, `INV-10`, `INV-11`, `INV-12`, `AT-31`..`AT-39`, `Layer 03`, `Layer 05` |
| Pre-merge deterministic audit evidence & convergence record | [08-verification-audit-report.md](./08-verification-audit-report.md) |
| Authoritative deployment, security & observability contract | [spec (5).md](../spec%20(5).md) sections 16 to 20, `ADR-0006`, `ADR-0009`, `ADR-0010`, `ADR-0011` |
