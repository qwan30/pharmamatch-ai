# Productionization baseline

Generated at `2026-12-30T22:02:46Z` from `D:\projects\buymed-project` on branch `chore/pharmamatch-productionization-audit` at `fbe5d1d7c3116ece6ed400620f1bd2971b55f4cc`.

## Scope

This packet contains local repository evidence only. The checked-in corpus is synthetic or test-fixture data. No customer records, provider calls, real-user study, Neptune trace, or deployment evidence was used.

## Measured facts

- Inventory records: 3216
- Inventory roots: datasets, data, evaluation, tests, contracts, docs/data, services, artifacts
- Explicitly excluded audit outputs: artifacts/eval, artifacts/data-audit, artifacts/productionization, artifacts/ci
- Confirmed customer records: 0
- Provider calls: 0
- Real-user study: False

## Command evidence

| command | returncode | output |
|---|---|---|
| git status --short | 0 | M .agents/skills/verify-pharmamatch/manifest.json
 M .agents/skills/verify-pharmamatch/scripts/copilot.ts
 M .agents/skills/verify-pharmamatch/scripts/documents.ts
 M .agents/skills/verify-pharmamatch/scripts/invoicing.ts
 M .agents/skills/verify-pharmamatch/scripts/journey.ts
 M .agents/skills/verify-pharmamatch/scripts/procurement.ts
 M .agents/skills/verify-pharmamatch/scripts/receiving.ts
 M .agents/skills/verify-pharmamatch/scripts/review.ts
 M .agents/skills/verify-pharmamatch/scripts/scope.test.mjs
 M .agents/skills/verify-pharmamatch/scripts/verify.ts
 M .gitignore
 M Makefile
 M README.md
 M apps/web/api/openapi.yaml
 M apps/web/components/operations/evaluations.tsx
 M apps/web/features/settings/foundation.tsx
 M apps/web/features/settings/index.tsx
 M apps/web/lib/core.generated.ts
 M apps/web/lib/generated.ts
 M apps/web/lib/labels.ts
 M apps/web/server/identity/core.ts
 M apps/web/server/identity/foundation.ts
 M apps/web/server/seed.ts
 M apps/web/server/settings.ts
 M apps/web/tests/extraction-ui.test.ts
 M contracts/generated/go/ai/client.go
 M contracts/generated/go/core/client.go
 M contracts/generated/go/internal/client.go
 M contracts/generated/python/ai.py
 M contracts/generated/python/core.py
 M contracts/generated/python/internal.py
 M contracts/generated/typescript/ai.ts
 M contracts/generated/typescript/core.ts
 M contracts/generated/typescript/internal.ts
 M contracts/openapi/ai.yaml
 M contracts/openapi/core.yaml
 M contracts/openapi/internal.yaml
 M data/pyproject.toml
 M data/src/pharmamatch_data/acquisition/__init__.py
 M data/uv.lock
 M docs/plan/20-wp08-handoff.md
 M docs/plan/21-wp09-handoff.md
 M docs/plan/22-wp10-handoff.md
 M docs/plan/23-wp11-handoff.md
 M docs/plan/24-wp12-handoff.md
 M docs/plan/multi-agent-procurement-intelligence.md
 M docs/plan/procurement-study-protocol.md
 M docs/release-checklist.md
 M evaluation/procurement/freeze.py
 M scripts/wp01/catalog_api.py
 M scripts/wp01/checks.py
 M scripts/wp01/generate.py
 M scripts/wp01/local.py
 M scripts/wp01/stack.py
 M scripts/wp01/test_contract.py
 M services/ai/pharmamatch/providers/config.py
 M services/ai/pharmamatch/providers/llm_client.py
 M services/ai/pharmamatch/providers/model_gateway.py
 M services/ai/pharmamatch/providers/retrieval_client.py
 M services/ai/tests/test_document_pipeline.py
 M services/ai/tests/test_research_copilot.py
 M services/core/internal/aiusage/aiusage.go
 M services/core/internal/auth/verify_test.go
 M services/core/internal/copilot/research_test.go
 M services/core/internal/copilot/research_tools.go
 M services/core/internal/platform/db/queries/ai_usage.sql.go
 M services/core/internal/platform/db/queries/reporting.sql.go
 M services/core/internal/procurement/weekly_optimizer.go
 M services/core/internal/procurement/weekly_optimizer_test.go
 M services/core/queries/ai_usage.sql
 M tests/eval/test_procurement_calibration.py
 M tests/integration/test_wp04_extraction.py
 M tests/integration/test_wp05_matching.py
 M tests/wp03_helpers.py
?? .agents/skills/verify-pharmamatch/scripts/recording.test.mjs
?? artifacts/data-audit/
?? artifacts/productionization/
?? db/migrations/0024_ai_usage_trace_fields.sql
?? docs/plan/25-full-completion-10-agent-plan.md
?? docs/plan/PRODUCT-BRIEF.md
?? docs/plan/ROLE-UX-PLAN.md
?? scripts/__init__.py
?? scripts/productionization_audit.py
?? scripts/provider_smoke.py
?? services/ai/pharmamatch/providers/provider_registry.py
?? services/ai/pharmamatch/providers/provider_resilience.py
?? services/ai/tests/test_provider_registry.py
?? services/ai/tests/test_provider_resilience.py
?? services/core/internal/procurement/purchase_priority.go
?? services/core/internal/procurement/purchase_priority_test.go
?? services/core/internal/procurement/workflow_reminders.go
?? services/core/internal/procurement/workflow_reminders_test.go
?? tests/eval/test_productionization_audit.py
?? tests/test_provider_smoke.py |
| git branch --show-current | 0 | chore/pharmamatch-productionization-audit |
| git rev-parse HEAD | 0 | fbe5d1d7c3116ece6ed400620f1bd2971b55f4cc |
| git log -n 10 --oneline | 0 | fbe5d1d Merge product demos and captions into the README
a38f41e docs: feature the product showcase and narrated walkthrough at the top of the README
d918f94 fix(ci): restore fourth original input mockup required by original-inputs.sha256
31d6d2e Merge all active worktrees (cleanup, stage1, procurement-intelligence, main-workspace) into main
eb521bc Merge Web UI, charts, demo media, and docs from web-docs-integrator
3dd672e Merge AI matching, real provider adapters, data, and evals from ai-data-integrator
b7adbb4 Merge core, db migrations, OpenAPI contracts, and infra from core-db-integrator
929108b feat(ai,data,eval): integrate real provider adapters, stage1 matching, procurement evals, and compose config
cca969d feat(core,db,contracts): integrate cleanup, stage1 matching, procurement step3, and DESC keyset queries
a527430 feat(web,docs): integrate BuyOps charts, Step 3 copilot decision packets, media, and procurement study docs |
| C:\Users\NITRO\AppData\Local\Programs\Python\Python312\python.exe -m pytest tests/eval/test_dataset.py tests/eval/test_dataset_documents.py tests/eval/test_split_leakage.py | 0 | ============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-8.4.2, pluggy-1.6.0
rootdir: D:\projects\buymed-project
plugins: anyio-4.13.0, Faker-40.23.0, asyncio-1.4.0, cov-7.1.0
asyncio: mode=Mode.STRICT, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
collected 31 items

tests\eval\test_dataset.py ..............                                [ 45%]
tests\eval\test_dataset_documents.py ssssss                              [ 64%]
tests\eval\test_split_leakage.py ...........                             [100%]

======================== 25 passed, 6 skipped in 5.30s ======================== |
| C:\Users\NITRO\AppData\Local\Programs\Python\Python312\python.exe -m evaluation.scripts.run_eval | 0 | {
  "suite": "smoke",
  "split": "validation",
  "profile": "smoke",
  "config": "baseline-exact",
  "release_eligible": false,
  "model_mode": "stub",
  "calibrated_auto_enabled": false,
  "run_id": "ff6f1d514d2e4af0bfa5e595137d3a84",
  "commit_sha": "fbe5d1d7c3116ece6ed400620f1bd2971b55f4cc",
  "dataset_sha256": "c4cbcff54ac26c06b2c07e506f2513f50e9767a1770b760fd987c9123d64ae09",
  "membership_sha256": "cfbe9bf60f611af0d9c678b43048ed9b78e9e096aa84ca2b89c804b1a93e2cdc",
  "config_sha256": "316cd579418a4f6a42708777697a9c90bdaaf74ad503d062b5aae0746f52d11e",
  "runner_sha256": "8c4de7d7b11a8376e1b5298086d64b0f1513753370650ebfa0c7c9cf1fa8e2a0",
  "metrics": {
    "verified_correct": 6,
    "unsafe_acceptance": 0,
    "missed_exact": 0,
    "validation_rows": 24,
    "eligible_coverage": 0.5,
    "uniquely_matchable": 12,
    "accepted": 6
  },
  "verdict": "PASS",
  "report_sha256": "76f351bb0f154f01d6856c2a4209320253b8c9af5de6c5521c2b1fd2042d7387"
} |
| C:\Users\NITRO\AppData\Local\Programs\Python\Python312\python.exe scripts/provider_smoke.py --allow-live | 0 | {"attempt_count": 0, "error_category": "UNCONFIGURED", "fallback_reason": "PROVIDER_UNCONFIGURED", "latency_ms": null, "missing_requirements": ["DEEPSEEK_API_KEY"], "model": "deepseek-chat", "network_attempted": false, "operation": "generate", "provider": "deepseek", "status": "NOT_RUN"} |
| D:\projects\buymed-project\services\ai\.venv\Scripts\python.exe -m pytest -q services/ai/tests | 0 | ........................................................................ [ 37%]
........................................................................ [ 75%]
................................................                         [100%]
============================== warnings summary ===============================
tests/test_dispatch_and_scan_api.py::test_dispatch_only_publishes_registered_tasks
tests/test_dispatch_and_scan_api.py::test_dispatch_only_publishes_registered_tasks
tests/test_dispatch_and_scan_api.py::test_dispatch_only_publishes_registered_tasks
tests/test_dispatch_and_scan_api.py::test_dispatch_only_publishes_registered_tasks
  D:\projects\buymed-project\services\ai\.venv\Lib\site-packages\celery\app\task.py:470: CDeprecationWarning:
      The 'queue' task attribute is deprecated and scheduled for removal in
      version 6.0. Use the task_routes setting instead.

    deprecated.warn(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
192 passed, 4 warnings in 27.43s |
| C:\Users\NITRO\AppData\Local\Programs\Python\Python312\python.exe scripts/ci/preflight.py --repo-root . --event-name local | 0 | {
  "event_name": "local",
  "event_action": "",
  "short_circuit_reason": "",
  "diff_source": "local_working_tree",
  "diff_available": true,
  "changed_files_count": 111,
  "changed_files": [
    ".agents/skills/verify-pharmamatch/manifest.json",
    ".agents/skills/verify-pharmamatch/scripts/copilot.ts",
    ".agents/skills/verify-pharmamatch/scripts/documents.ts",
    ".agents/skills/verify-pharmamatch/scripts/invoicing.ts",
    ".agents/skills/verify-pharmamatch/scripts/journey.ts",
    ".agents/skills/verify-pharmamatch/scripts/procurement.ts",
    ".agents/skills/verify-pharmamatch/scripts/receiving.ts",
    ".agents/skills/verify-pharmamatch/scripts/recording.test.mjs",
    ".agents/skills/verify-pharmamatch/scripts/review.ts",
    ".agents/skills/verify-pharmamatch/scripts/scope.test.mjs",
    ".agents/skills/verify-pharmamatch/scripts/verify.ts",
    ".gitignore",
    "Makefile",
    "README.md",
    "apps/web/api/openapi.yaml",
    "apps/web/components/operations/evaluations.tsx",
    "apps/web/features/settings/foundation.tsx",
    "apps/web/features/settings/index.tsx",
    "apps/web/lib/core.generated.ts",
    "apps/web/lib/generated.ts",
    "apps/web/lib/labels.ts",
    "apps/web/server/identity/core.ts",
    "apps/web/server/identity/foundation.ts",
    "apps/web/server/seed.ts",
    "apps/web/server/settings.ts",
    "apps/web/tests/extraction-ui.test.ts",
    "artifacts/data-audit/DATA_PROVENANCE.md",
    "artifacts/data-audit/PII_AND_LICENSE_REVIEW.md",
    "artifacts/data-audit/inventory.csv",
    "artifacts/data-audit/inventory.json",
    "artifacts/data-audit/schema-map.md",
    "artifacts/productionization/BROWSER_VERIFICATION.md",
    "artifacts/productionization/CI_AUDIT.md",
    "artifacts/productionization/EXECUTION_LOG.md",
    "artifacts/productionization/FINAL_REPORT.md",
    "artifacts/productionization/FINAL_VERIFICATION.md",
    "artifacts/productionization/OPEN_BLOCKERS.md",
    "artifacts/productionization/RELEASE_CHECKLIST.md",
    "artifacts/productionization/SERVICE_INVENTORY.md",
    "artifacts/productionization/STACK_VERIFICATION.md",
    "artifacts/productionization/baseline.json",
    "artifacts/productionization/baseline.md",
    "artifacts/productionization/browser-run-evidence.json",
    "artifacts/productionization/claim-evidence.json",
    "artifacts/productionization/metrics.csv",
    "contracts/generated/go/ai/client.go",
    "contracts/generated/go/core/client.go",
    "contracts/generated/go/internal/client.go",
    "contracts/generated/python/ai.py",
    "contracts/generated/python/core.py",
    "contracts/generated/python/internal.py",
    "contracts/generated/typescript/ai.ts",
    "contracts/generated/typescript/core.ts",
    "contracts/generated/typescript/internal.ts",
    "contracts/openapi/ai.yaml",
    "contracts/openapi/core.yaml",
    "contracts/openapi/internal.yaml",
    "data/pyproject.toml",
    "data/src/pharmamatch_data/acquisition/__init__.py",
    "data/uv.lock",
    "db/migrations/0024_ai_usage_trace_fields.sql",
    "docs/plan/20-wp08-handoff.md",
    "docs/plan/21-wp09-handoff.md",
    "docs/plan/22-wp10-handoff.md",
    "docs/plan/23-wp11-handoff.md",
    "docs/plan/24-wp12-handoff.md",
    "docs/plan/25-full-completion-10-agent-plan.md",
    "docs/plan/PRODUCT-BRIEF.md",
    "docs/plan/ROLE-UX-PLAN.md",
    "docs/plan/multi-agent-procurement-intelligence.md",
    "docs/plan/procurement-study-protocol.md",
    "docs/release-checklist.md",
    "evaluation/procurement/freeze.py",
    "scripts/__init__.py",
    "scripts/productionization_audit.py",
    "scripts/provider_smoke.py",
    "scripts/wp01/catalog_api.py",
    "scripts/wp01/checks.py",
    "scripts/wp01/generate.py",
    "scripts/wp01/local.py",
    "scripts/wp01/stack.py",
    "scripts/wp01/test_contract.py",
    "services/ai/pharmamatch/providers/config.py",
    "services/ai/pharmamatch/providers/llm_client.py",
    "services/ai/pharmamatch/providers/model_gateway.py",
    "services/ai/pharmamatch/providers/provider_registry.py",
    "services/ai/pharmamatch/providers/provider_resilience.py",
    "services/ai/pharmamatch/providers/retrieval_client.py",
    "services/ai/tests/test_document_pipeline.py",
    "services/ai/tests/test_provider_registry.py",
    "services/ai/tests/test_provider_resilience.py",
    "services/ai/tests/test_research_copilot.py",
    "services/core/internal/aiusage/aiusage.go",
    "services/core/internal/auth/verify_test.go",
    "services/core/internal/copilot/research_test.go",
    "services/core/internal/copilot/research_tools.go",
    "services/core/internal/platform/db/queries/ai_usage.sql.go",
    "services/core/internal/platform/db/queries/reporting.sql.go",
    "services/core/internal/procurement/purchase_priority.go",
    "services/core/internal/procurement/purchase_priority_test.go",
    "services/core/internal/procurement/weekly_optimizer.go",
    "services/core/internal/procurement/weekly_optimizer_test.go",
    "services/core/internal/procurement/workflow_reminders.go",
    "services/core/internal/procurement/workflow_reminders_test.go",
    "services/core/queries/ai_usage.sql",
    "tests/eval/test_procurement_calibration.py",
    "tests/eval/test_productionization_audit.py",
    "tests/integration/test_wp04_extraction.py",
    "tests/integration/test_wp05_matching.py",
    "tests/test_provider_smoke.py",
    "tests/wp03_helpers.py"
  ],
  "docs_only": false,
  "candidate_trust": "trusted",
  "cache_mode": "readwrite",
  "cache_write_allowed": true,
  "strict_release": false,
  "strict_release_ok": false,
  "missing_release_manifests": [
    "runnable full M09 evaluation harness + frozen-test.sha256",
    "docs/release-checklist.md has 1 pending_wp row(s) (must be 0 for release)",
    "docs/release-checklist.md missing passing scenario(s): AT-38"
  ],
  "activation_errors": [],
  "has_contracts": true,
  "has_migrations": true,
  "has_core_go": true,
  "has_ai_python": true,
  "has_web_node": true,
  "has_e2e": true,
  "has_eval_data": true,
  "has_eval_smoke": true,
  "has_eval_full": false,
  "has_eval": true,
  "has_lockfiles": true,
  "has_all_lockfiles": true,
  "has_verify_skill_doc": true,
  "has_verify_skill": true,
  "verify_skill_full_ready": true,
  "verify_skill_scope": "all",
  "has_fault_suite": true,
  "has_release_checklist_complete": false,
  "run_plan_ci_gate": true,
  "run_contracts": true,
  "run_core_go": true,
  "run_ai_python": true,
  "run_web_node": true,
  "run_integration": true,
  "run_e2e": true,
  "run_eval_smoke": true,
  "run_data": true
} |
| C:\mingw64\mingw64\bin\mingw32-make.EXE dataset-verify | 0 | uv run --project data --frozen --no-sync python -m datasets.generator --output artifacts/data/development-v4 --verify
{
  "schema_version": 1,
  "corpus": "synthetic_regression_v1",
  "profile": "development",
  "classification": "SYNTHETIC",
  "release_eligible": false,
  "holdout_status": "development_only",
  "human_reviewed": false,
  "annotation_provenance": "seeded_latent_records",
  "source_rights": "synthetic_local_only",
  "group_policy": "connected_components_v1",
  "seed": "pharmamatch-development-v1",
  "as_of": "2026-08-15",
  "counts": {
    "matching": 12000,
    "components": 20,
    "skus": 5000,
    "families": 500,
    "suppliers": 40,
    "offers": 10000,
    "offer_revisions": 12000,
    "copilot": 200,
    "workflows": 60,
    "exact": 3800,
    "hard_negative": 3000,
    "noisy": 4000,
    "ambiguous": 600,
    "no_match": 600,
    "documents": 260,
    "ocr_pages": 300
  },
  "splits": {
    "train": {
      "matching": 6000,
      "case_counts": {
        "exact": 1900,
        "noisy": 2000,
        "no_match": 300,
        "hard_negative": 1500,
        "ambiguous": 300
      }
    },
    "calibration": {
      "matching": 1800,
      "case_counts": {
        "exact": 570,
        "noisy": 600,
        "no_match": 90,
        "hard_negative": 450,
        "ambiguous": 90
      }
    },
    "validation": {
      "matching": 1800,
      "case_counts": {
        "exact": 570,
        "noisy": 600,
        "no_match": 90,
        "hard_negative": 450,
        "ambiguous": 90
      }
    },
    "test": {
      "matching": 2400,
      "case_counts": {
        "exact": 760,
        "noisy": 800,
        "no_match": 120,
        "hard_negative": 600,
        "ambiguous": 120
      }
    }
  },
  "renderer": {
    "font": "arial.ttf",
    "font_sha256": "edfbd22a3d088fc2f5d7c79b8c9c732df6dc878a60f0a80be0f92a3c7a634404",
    "pillow": "13.0.0",
    "reportlab": "5.1.3",
    "openpyxl": "3.1.5"
  },
  "split_membership_sha256": "dccd18ba765ebd09f6db319c83e77401f86583ed3e0dad3de88d44e99c9166d0",
  "dataset_sha256": "06be8ca73ebc0c28fccdfa4d34ff516d3910f8182801666a3902d536b6307f2e"
} |
| C:\mingw64\mingw64\bin\mingw32-make.EXE dp-lint dp-test | 0 | uv run --project data --frozen --no-sync ruff check data/src data/tests datasets/generator evaluation tests/eval scripts/data
All checks passed!
uv run --project data --frozen --no-sync python -m pytest -q data/tests tests/eval
.............................................s...............s.......sss [ 27%]
ssss.................................................................... [ 54%]
........................................................................ [ 81%]
..................................................                       [100%]
257 passed, 9 skipped in 108.48s (0:01:48) |
| gh pr status --json number,state,url,headRefName,baseRefName | 0 | {"createdBy":[{"baseRefName":"main","headRefName":"fix/ci-data-corpus-v3","number":14,"state":"OPEN","url":"https://github.com/qwan30/pharmamatch-ai/pull/14"},{"baseRefName":"main","headRefName":"fix/ci-data-corpus-v2","number":13,"state":"OPEN","url":"https://github.com/qwan30/pharmamatch-ai/pull/13"},{"baseRefName":"main","headRefName":"fix/ci-data-corpus","number":12,"state":"OPEN","url":"https://github.com/qwan30/pharmamatch-ai/pull/12"}],"needsReview":[{"baseRefName":"main","headRefName":"dependabot/github_actions/actions/upload-artifact-7.0.2","number":10,"state":"OPEN","url":"https://github.com/qwan30/pharmamatch-ai/pull/10"},{"baseRefName":"main","headRefName":"dependabot/github_actions/actions/download-artifact-8.0.2","number":9,"state":"OPEN","url":"https://github.com/qwan30/pharmamatch-ai/pull/9"},{"baseRefName":"main","headRefName":"dependabot/github_actions/actions/attest-build-provenance-4.2.2","number":8,"state":"OPEN","url":"https://github.com/qwan30/pharmamatch-ai/pull/8"},{"baseRefName":"main","headRefName":"dependabot/github_actions/hashicorp/setup-terraform-4.0.1","number":7,"state":"OPEN","url":"https://github.com/qwan30/pharmamatch-ai/pull/7"},{"baseRefName":"main","headRefName":"dependabot/github_actions/actions/setup-node-7.2.0","number":6,"state":"OPEN","url":"https://github.com/qwan30/pharmamatch-ai/pull/6"}]} |
