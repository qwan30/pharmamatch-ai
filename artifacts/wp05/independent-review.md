# WP05 Independent Adversarial Review

- **Date (UTC):** 2026-12-13
- **Reviewer:** `reviewer` (Independent Clean-Context Read-Only Verifier; zero edits to code, contracts, migrations, infra, or tests)
- **Branch / Base Head:** `feat/full-release-wp03-wp12` over `a5a0858` (WP05 working tree prior to WP05 closeout commit)
- **Verdict:** **PASS** (0 blocking defects; 3 non-blocking advisories for WP06+ / closeout)

---

## 1. Independent Executed Verification (`measured`)

Every command below was executed directly by `reviewer` against the live 13-container `pmwp01` stack and working tree:

| Check | Command | Observed Result |
|---|---|---|
| Plan, CI/CD & Original Inputs SHA-256 | `py -3.12 scripts/ci/verify_plan_and_cicd.py --repo-root .` | `Overall: PASS (7/7 passed, 0 errors)` — 4/4 original user files byte-exact against `scripts/ci/original-inputs.sha256` (exit `0`) |
| Live 13-Service Stack Health | `./scripts/wp01/dev.ps1 health` | `13 services healthy. Core readiness tested: True` (exit `0`) |
| Full Static & Architecture Lint Gate | `./scripts/wp01/dev.ps1 lint` | `15 checks and 30 rejected violations` (`go_boundaries`, `py_ast_guard`, `rls_ddl_lint`, `gofmt`, `go vet`, `golangci-lint` 0 issues, `sqlc compile/diff`, `ruff check/format` 41 files, `pyright` 0 errors, `web_token_guard`, `tsc`, `web_index_guard`, verification `tsc`; exit `0`) |
| Contract & Generated Client Drift | `./scripts/wp01/dev.ps1 test-contract` | `Ran 6 tests -> OK`, `TestProblemEnvelope PASS`, Go & TS generated clients compile cleanly (exit `0`) |
| Cross-Language Go/Python `G01`–`G11` Parity | `go test -race -count=1 -v ./internal/matching/...` & `pytest -q services/ai/tests -k "gate or match"` | Go: `TestVerifyAllGatesParity221Vectors` `PASS` (`Verified 221/221 cross-language G01-G11 parity vectors`); Python: `7 passed` (221/221 vectors + Hypothesis + pipeline/Qdrant tests; exit `0`) |
| Live `worker-match` UID & Env Isolation | `docker compose -p pmwp01 exec -T worker-match id` & `env` filter | `uid=65534(nobody) gid=65534(nogroup)`, `MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false`, `QDRANT_URL=http://qdrant:6333`, zero `MINIO_*`/`DATABASE_*`/`POSTGRES_*`/`DB_PASS` env vars |
| Live PostgreSQL RLS & Role Audit | `psql` query on `pg_class` and `pg_roles` | `41` `FORCE ROW LEVEL SECURITY` tables; `pharmamatch_app` (`rolbypassrls=f, rolsuper=f`), `pharmamatch_login` (`rolbypassrls=f, rolsuper=f`) |

---

## 2. Adversarial Audit Findings by Control Area

### 2.1 PostgreSQL RLS & Migration (`db/migrations/0005_matching_and_index.sql`) — PASS
- All 4 new WP05 tables (`catalog_index_generations`, `match_runs`, `match_candidates`, `match_decisions`) enforce `tenant_id uuid NOT NULL REFERENCES organizations(id)`, `UNIQUE(tenant_id, id)`, `ENABLE`/`FORCE ROW LEVEL SECURITY`, `tenant_boundary` policy on `pharmamatch_app` using `nullif(current_setting('app.current_tenant_id', true), '')::uuid`, and composite FKs including `FOREIGN KEY (tenant_id, sku_id, sku_revision_id) REFERENCES sku_revisions(tenant_id, sku_id, id)`.
- `catalog_index_single_active` unique partial index enforces at most one `ACTIVE` generation per tenant.
- `match_decisions` enforces `INV-02` at SQL constraint level: `CHECK (decision NOT IN ('AUTO_MATCHED','MANUAL_MATCHED') OR (selected_sku_id IS NOT NULL AND selected_sku_revision_id IS NOT NULL))`.
- `match_candidates` grants `SELECT, INSERT` only; `match_decisions` grants `SELECT, INSERT, UPDATE(is_current)` only. Live DB confirms `41` FORCE RLS tables and `0` `BYPASSRLS` roles.

### 2.2 Go Core Authoritative Gate Guard, Strict Fencing & Policy Enforcement — PASS
- `services/core/internal/matching/matching.go` (`RecordMatchResult`):
  - Enforces `PolicyVersion == "policy-v1"` (`422 MATCH_POLICY_MISMATCH` on mismatch), acquires `LockJobWithClock` (`FOR UPDATE`, strict `lease_until > clock_timestamp()` -> `409 STALE_FENCE` with 0 writes), and verifies `InputHash`.
  - Validates every candidate's `SummarizeGates(c.Gates)` so `c.EligibleForAuto && !gSum.AllPassed` returns `422 MATCH_POLICY_MISMATCH`.
  - For `AUTO_MATCHED`: checks live SQL `sku_revisions` (`ACTIVE` + `RevisionActive` + `IsCurrentRevision`), non-empty `rowRev.EvidenceIds`, `gSum.AllPassed && selectedCand.EligibleForAuto`, and when `CALIBRATED_AUTO_ENABLED=false` enforces `UsedExactFastPath && ExactMatch && Gates.G01 == "PASS" && CalibratedPBps == nil` (returning `422 MATCH_POLICY_MISMATCH` otherwise).
- `services/core/internal/matching/gates.go` & `services/ai/pharmamatch/matching/gates.py`: Verified `221/221` identical `G01`–`G11` verdicts across Go and Python using exact arithmetic (`math/big` in Go, `Decimal` in Python).

### 2.3 Hybrid Matching, Qdrant Generation Promotion & Safe Degradation — PASS
- Live evidence verified across all WP05 logs and verify bundles:
  - `AT-07` (`artifacts/wp05/at07-exact-fast-path.log`): Exact verified identifier fast-path produced `AUTO_MATCHED` with `exactFastPath=True`, `semantic=False`, `calibratedPBps=None`.
  - `AT-08` & `AT-09` (`artifacts/wp05/at08-at09-hard-negatives-and-review.log`): Hard negatives (`G04_CONFLICT`, `G05_CONFLICT`) and ambiguous/unknown rows produced `autoMatched=0` (`REJECTED_CONFLICT` / `NEEDS_REVIEW`).
  - `AT-10` (`artifacts/wp05/at10-typo-and-policy-gate.log`): Vietnamese typo/accent-loss retrieved gold SKU into candidates (`in_candidates=True`) while `CALIBRATED_AUTO_ENABLED=false` blocked auto-match (`decision=NEEDS_REVIEW`).
  - `AT-11` (`artifacts/wp05/at11-stale-sku-qdrant-degradation.log`): Archived SKU blocked (`NEEDS_REVIEW`), `simulateQdrantOutage` degraded safely (`retrievalDegraded=True`, `autoMatched=0`), and Go Core rejected forged policy violation with `422 MATCH_POLICY_MISMATCH`.
  - `AT-34` & `AT-01` (`artifacts/wp05/at34-at01-index-and-vector-isolation.log`): Interrupted rebuild and count-mismatch generation promotion both marked `FAILED` while preserving previous active generation unchanged; Tenant B received `0` Qdrant hits for Tenant A SKU; `artifacts/verify/{catalog-and-indexing,document-ingestion-ocr}/db-invariants.json` confirm `restricted_tables=41`, `match_runs=1`, `match_decisions=2`, `malicious_non_scan_jobs=0`, `0` axe-core violations, `0` console errors.

---

## 3. Non-Blocking Advisories (Tracked for WP06+ / Closeout)

1. **Gate Conflict Badge Tone (`apps/web/components/documents/matches.tsx:25,32`):** Backend emits `"CONFLICT"` for failed hard gates (`G01`–`G11`), whereas `gateTone` and `failedGates` check `=== "FAIL"`. Because `candidate.rejectionReasons.length > 0` still renders the red danger banner, this is non-blocking, but WP06 should update both checks to `val === "CONFLICT" || val === "FAIL"` so failed gate pills render in danger red rather than neutral grey.
2. **Defense-in-Depth SQL Gate Recomputation (`services/core/internal/matching/matching.go`):** In WP05, `RecordMatchResult` validates `SummarizeGates(selectedCand.Gates)` plus live SQL `sku_revisions` active/current status and `row_revisions.evidence_ids`. In WP06 (alongside `CONFIRM_MATCH` review resolution per `INV-14`), wire Go Core `VerifyAllGates(obsFromSQL, candFromSQL)` directly against SQL `row_revisions` + `sku_revisions` attributes so even a compromised AI worker fabricating `gates: PASS` cannot bypass Go Core's independent gate verifier.
3. **Checklist Closeout (`docs/release-checklist.md`):** Close WP05 scenarios (`AT-01` vector isolation, `AT-07`, `AT-08`, `AT-09`, `AT-10`, `AT-11`, `AT-34`) while keeping WP06–WP12 scenarios `pending_wp` and leaving untracked `docs/spec-data-pipeline.md` unstaged.
