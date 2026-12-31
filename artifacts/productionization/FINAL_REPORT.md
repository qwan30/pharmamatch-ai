# PharmaMatch productionization evidence report

Generated `2026-12-30T22:02:46Z`. This is a local evidence packet, not a production release claim.

## Result

The repository baseline and bounded data audit completed locally. Existing safety boundaries and synthetic-only status were preserved. Independent holdout, provider, browser, observability, and staging evidence remain open.

- Inventory files measured: 3216
- Derived/cache assets counted outside the primary record list: 2798
- Provenance classes: derived_or_cache=2798, synthetic=294, test_fixture=30, unknown=94
- Split input counts: train=80, calibration=24, validation=24, test=32
- Synthetic development manifest: matching=12000, documents=260, test_matching=2400, release_eligible=False
- Dataset verifier command: returncode=0
- Data pipeline lint/test command: returncode=0
- Synthetic validation smoke: verdict=PASS, rows=24, unsafe_acceptance=0, release_eligible=False
- Provider configuration smoke: status=NOT_RUN, error_category=UNCONFIGURED, network_attempted=False. This is not live-provider evidence.
- AI unit suite: returncode=0.
- Confirmed customer records: 0
- Provider/model exercised: none
- Real-user study: not run
- Deployment: not attempted

## Preflight

- strict_release_ok: False
- blockers: runnable full M09 evaluation harness + frozen-test.sha256, docs/release-checklist.md has 1 pending_wp row(s) (must be 0 for release), docs/release-checklist.md missing passing scenario(s): AT-38

## Surface coverage

- Browser journeys: 8/8 HEAD-pinned recorded scopes passed with source_worktree_digest=fe83df4887d7ac84bf9b785d736dc65c5c365fd13061f588cb5ee054fcef6df0; worktree_dirty=true. See `BROWSER_VERIFICATION.md`.
- Browser recording contract: complete. Missing per-journey fields are listed in `BROWSER_VERIFICATION.md`.
- Browser evidence consistency: consistent. The ledger is compared with each referenced mutable artifact.
- Dataset validation: `dataset-verify` returncode=0; `dp-lint dp-test` returncode=0.
- CI-host observation: `gh pr status` returncode=0; no current branch PR is treated as hosted CI evidence.
- CI workflow inventory: 4 workflows recorded with concurrency and permissions observations. See `CI_AUDIT.md`.
- Provider abstraction: the typed local registry is wired into extraction and retrieval dispatch, with deterministic stub adapters and persisted attempt count, fallback reason, and policy version trace fields. Provider performance remains unmeasured.
- Security checks: the standalone local security suite passed 10 tests and 12 subtests. See `artifacts/wp01/security-scenarios.log`.
- External provider, hosted observability approval, and staging checks: not run or approved. Local observability passed in `artifacts/wp12/observability-local-verification.md`.

## Command evidence

| command | returncode | started_at_utc | finished_at_utc | duration_seconds |
|---|---|---|---|---|
| git status --short | 0 | 2026-12-30T22:02:07Z | 2026-12-30T22:02:08Z | 0.062 |
| git branch --show-current | 0 | 2026-12-30T22:02:08Z | 2026-12-30T22:02:08Z | 0.031 |
| git rev-parse HEAD | 0 | 2026-12-30T22:02:08Z | 2026-12-30T22:02:08Z | 0.047 |
| git log -n 10 --oneline | 0 | 2026-12-30T22:02:08Z | 2026-12-30T22:02:08Z | 0.047 |
| C:\Users\NITRO\AppData\Local\Programs\Python\Python312\python.exe -m pytest tests/eval/test_dataset.py tests/eval/test_dataset_documents.py tests/eval/test_split_leakage.py | 0 | 2026-12-30T22:02:08Z | 2026-12-30T22:02:16Z | 7.969 |
| C:\Users\NITRO\AppData\Local\Programs\Python\Python312\python.exe -m evaluation.scripts.run_eval | 0 | 2026-12-30T22:02:16Z | 2026-12-30T22:02:16Z | 0.203 |
| C:\Users\NITRO\AppData\Local\Programs\Python\Python312\python.exe scripts/provider_smoke.py --allow-live | 0 | 2026-12-30T22:02:16Z | 2026-12-30T22:02:16Z | 0.625 |
| D:\projects\buymed-project\services\ai\.venv\Scripts\python.exe -m pytest -q services/ai/tests | 0 | 2026-12-30T22:02:16Z | 2026-12-30T22:02:46Z | 29.766 |
| C:\Users\NITRO\AppData\Local\Programs\Python\Python312\python.exe scripts/ci/preflight.py --repo-root . --event-name local | 0 | 2026-12-30T22:02:46Z | 2026-12-30T22:02:46Z | 0.281 |
| C:\mingw64\mingw64\bin\mingw32-make.EXE dataset-verify | 0 | 2026-12-30T21:59:47Z | 2026-12-30T22:00:15Z | 27.859 |
| C:\mingw64\mingw64\bin\mingw32-make.EXE dp-lint dp-test | 0 | 2026-12-30T22:00:15Z | 2026-12-30T22:02:06Z | 111.141 |
| gh pr status --json number,state,url,headRefName,baseRefName | 0 | 2026-12-30T22:02:06Z | 2026-12-30T22:02:07Z | 1.797 |

See `baseline.json`, `metrics.csv`, `claim-evidence.json`, and `OPEN_BLOCKERS.md` for reproducible evidence and limits.
