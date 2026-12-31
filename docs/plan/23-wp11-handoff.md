# WP11 Handoff: Data Pipeline, Golden Dataset Infrastructure, Evaluation Harness, and Load Benchmarking


> Evidence note: Missing historical run artifacts are marked explicitly below. Historical measurements are not re-certified by the current audit.

Branch: `feat/full-release-wp03-wp12` (WP11 additions in working tree past `4465bbd`)
Plans: [golden-dataset-plan.md](./golden-dataset-plan.md), [data-pipeline-plan.md](./data-pipeline-plan.md), [data-pipeline-acceptance.md](./data-pipeline-acceptance.md)

## Delivered Scope
- **Evaluation Persistence & Contracts (`db/migrations/0011_eval_runs.sql`, `services/core/internal/reporting/eval_runs.go`, `services/core/cmd/api/evaluation.go`, `contracts/openapi/core.yaml`):**
  - Immutable `eval_runs` and `eval_results` (`FORCE ROW LEVEL SECURITY`, `SELECT, INSERT`-only privileges, DB `CHECK` tying `manifest_sha256` to UTF-8 `manifest_text`, `/api/v1/eval/runs` RBAC restricted to `evaluation.manage`).
- **Data Pipeline & Offline Evaluation Harness (`data/`, `datasets/`, `evaluation/`, `tests/eval/`):**
  - Deterministic acquisition, quality parity checks (`DP_GO_PREFLIGHT`, `DP_GO_PARITY`), group-disjoint split leakage checks, 8-method comparison runner (`exact_only`, `fuzzy_only`, `bm25_only`, `dense_only`, `hybrid_rrf`, `hybrid_rerank`, `hybrid_rerank_gates`, `calibrated_policy`), public layout safety rejection script (`60` CC BY 4.0 Hyperbots template images + degraded scans in `artifacts/wp11/public-layouts/`), and fail-closed `release_gate.py` / `component_proof.py` validators.
- **Load & Latency Suite (`scripts/load/`, `tests/load/`):**
  - Multi-account k6 HTTP read suite (`admin`, `buyer`, `manager`), single-query matching latency microbenchmarks (5,000 SKUs in-memory), and 5-file async worker batch test.

## Measured Verification Evidence
- Data & Eval Test Suite (same-rev-data.log (artifact unavailable in the current checkout)): `dp-lint` exit `0`, `pytest` `226 passed, 7 skipped` (the 7 skipped tests require `DP_INTEGRATION=1` Dagster/MinIO stack; both Go parity tests ran and passed).
- Core Persistence Integration (same-rev-integration.log (artifact unavailable in the current checkout)): `test_wp11_evaluations.py` PASS (`Buyer` denied `403`, `Admin` pinned run immutable and tenant-scoped).
- 8-Method Development Comparison (manifest.json (artifact unavailable in the current checkout)): `commit_sha: 4465bbd`, `model_mode: "stub"`, `calibrated_auto_enabled: false`, `candidate_gate: "NOT_ELIGIBLE"`, `release_eligible: false`; `VERIFIED_IDENTIFIER` produced `760/760` correct decisions across `4` independent components (`cp95_lower: 0.47287`); `CALIBRATED_AUTO` `0` decisions.
- Release Gate Self-Test: `release_gate.py self-test` PASS (`14/14` tests); `test_ablation_report.py` & `test_components_gate.py` PASS.
- Load Benchmark (k6-load-report.json (artifact unavailable in the current checkout)): `10,188` valid HTTP reads across `45m35s` (`20`/`25`/`20` VUs with `5s` think time), `0` errors / `429`s, p95 `15.7-50.0 ms` (`max pending jobs = 0`).
- Independent review artifact is unavailable in the current checkout, so no current PASS claim is made. See [OPEN_BLOCKERS.md](../../artifacts/productionization/OPEN_BLOCKERS.md).

## Pending Scope (External Blockers - Do Not Fabricate)
- **`AT-38` Held-Out Evaluation:** Requires `>= 100` human-authored synthetic matching cases and `>= 30` independently audited document fixtures, `MODEL_MODE=real` API credentials, frozen `datasets/manifests/frozen-test.sha256`, `evaluation/configs/release.yaml`, and private sealed scorer hashes (`PM_EVAL_REPORT_SHA256`, etc.).
- **Calibration Safety:** `CALIBRATED_AUTO_ENABLED` remains `false` until real-model held-out evaluation achieves the statistical Clopper-Pearson gate (`>= 598` zero-error independent decisions).
