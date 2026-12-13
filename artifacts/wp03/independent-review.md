# WP03 Independent Adversarial Review

- **Date (UTC):** 2026-12-13
- **Reviewer:** `reviewer` (Independent Clean-Context Read-Only Verifier; zero edits to code, contracts, migrations, infra, or tests)
- **Branch / Base Head:** `feat/full-release-wp03-wp12` over `4827a32` (WP03 working tree prior to WP03 closeout commit)
- **Verdict:** **PASS** (0 blocking defects; 3 non-blocking advisories for WP04+ / closeout hygiene)

---

## 1. Independent Executed Verification (`measured`)

Every command below was executed directly by `reviewer` against the live 11-container `pmwp01` stack and working tree:

| Check | Command | Observed Result |
|---|---|---|
| Plan, CI/CD & Original Inputs SHA-256 | `py -3.12 scripts/ci/verify_plan_and_cicd.py --repo-root .` | `Overall: PASS (7/7 passed, 0 errors)` (exit `0`) |
| Byte-Exact Original 4 Inputs | Python SHA-256 check against `scripts/ci/original-inputs.sha256` | `4/4 True` (`docs/spec (5).md`, `docs/design (2).md`, `docs/Buymed_Applied_AI_Engineer_JD.md`, BuyOps `.jpg`) |
| Live 11-Service Stack Health | `./scripts/wp01/dev.ps1 health` | `11 services healthy. Core readiness tested: True` (exit `0`) |
| Full Static & Architecture Lint Gate | `./scripts/wp01/dev.ps1 lint` | `15 checks and 30 rejected violations` (`go_boundaries`, `py_ast_guard`, `rls_ddl_lint`, `gofmt`, `go vet`, `golangci-lint` 0 issues, `sqlc compile/diff`, `ruff check/format`, `pyright` 0 errors, `web_token_guard`, `tsc`, `web_index_guard`, verification `tsc`; exit `0`) |
| Contract & Generated Client Drift | `./scripts/wp01/dev.ps1 test-contract` | `Ran 4 tests -> OK`, `TestProblemEnvelope PASS`, Go & TS generated clients compile cleanly (exit `0`) |
| Live `worker-scan` UID & Env Isolation | `docker compose -p pmwp01 exec -T worker-scan id` & `env` filter | `uid=65534(nobody) gid=65534(nogroup)`, `MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false`, zero `MINIO_*`/`DATABASE_*`/`POSTGRES_*`/`DB_PASS` env vars |
| Live PostgreSQL RLS & Role Audit | `psql` query on `pg_class` and `pg_roles` | `30` `FORCE ROW LEVEL SECURITY` tables; `pharmamatch_app` (`rolbypassrls=f, rolsuper=f`), `pharmamatch_login` (`rolbypassrls=f, rolsuper=f`) |

---

## 2. Adversarial Audit Findings by Control Area

### 2.1 PostgreSQL RLS & Migration (`db/migrations/0003_jobs_outbox_storage.sql`) — PASS
- All 6 WP03 tables (`documents`, `document_pages`, `file_scan_results`, `jobs`, `job_attempts`, `outbox_events`) enforce `tenant_id uuid NOT NULL REFERENCES organizations(id)`, `UNIQUE(tenant_id, id)`, `ENABLE`/`FORCE ROW LEVEL SECURITY`, `tenant_boundary` policy on `pharmamatch_app` using `nullif(current_setting('app.current_tenant_id', true), '')::uuid`, composite FKs, explicit `CHECK`s, and column-scoped `GRANT`s.
- `file_scan_results` is immutable via `BEFORE UPDATE OR DELETE OR TRUNCATE` trigger (`protect_scan_result()`) and `SELECT, INSERT`-only privileges.
- `pm_due_tenants()`, `pm_job_tenant(uuid)`, and `pm_document_tenant(uuid)` use `SECURITY DEFINER SET search_path = pg_catalog, public`, are revoked from `PUBLIC`, and are granted exclusively to `pharmamatch_login`. Zero `BYPASSRLS` roles exist.

### 2.2 Durable Job Ledger, Strict Lease Fencing & TLA+ (`INV-04`, `AT-31`, `AT-32`, H4) — PASS
- `services/core/queries/jobs.sql`: `LockJobWithClock` acquires `FOR UPDATE` and evaluates `lease_until > clock_timestamp()` (strict `>`, live clock, never `now()`). `HeartbeatJobRow`, `CompleteJobRow`, and `FailJobRow` also enforce `AND lease_until > clock_timestamp()` in SQL; `ReclaimExpiredJob` uses the exact complement `lease_until <= clock_timestamp()`.
- `services/core/internal/documents/documents.go`: `RecordScanResult` and `OpenQuarantineContent` both lock the job via `LockJobWithClock` and validate `jobs.ValidateActiveLease`; stale/expired callers receive `409 STALE_FENCE` and roll back with zero persisted scan results, document updates, or outbox rows.
- `formal/tla/JobOutboxLeaseFencing.tla`: Matches SQL semantics with strict `clock < leaseUntil[j]` in `WorkerCommit`/`WorkerHeartbeat`/`NoStaleFenceCommit` and `clock >= leaseUntil[j]` in `ReconcilerReclaimExpired`.
- Live fault logs (`artifacts/wp03/at31-worker-kill-recovery.log`, `artifacts/wp03/at32-broker-loss-stale-fence.log`) confirm real `docker compose kill -s SIGKILL worker-scan` pre-commit recovery, post-commit/pre-ack zero-duplicate replay, pre-reconciler expired-lease `409 STALE_FENCE` across all 4 internal worker endpoints with 0 writes, and broker `FLUSHDB` + `restart` reconciler redrive.

### 2.3 Isolated Credential-Free Network-Disabled Scanner Sandbox (`INV-11`, `AT-06`, M1) — PASS
- `services/ai/pharmamatch/security/sandbox_scanner.py`: `scan_bytes_isolated()` executes a child process with `shell=False`, scrubbed environment (`_scrubbed_env`, zero `PM_WORKLOAD_KEY` or storage/DB credentials), bytes piped via `stdin` (no untrusted file written to disk), `install_network_guard()` blocking `socket`, POSIX `RLIMIT_CPU`/`RLIMIT_FSIZE`, and immediate `proc.kill()` on `abort_event` (`409 STALE_FENCE`).
- `services/ai/pharmamatch/workers/celery_app.py`: Dedicated Redis broker (`redis://broker:6379/0`, `noeviction`), `result_backend=None`, `task_acks_late=True`, `task_reject_on_worker_lost=True`, `worker_prefetch_multiplier=1`, `visibility_timeout=600`, `autoretry_for=()`, `max_retries=0`.
- Live `AT-06` evidence (`artifacts/wp03/at06-quarantine-rejections.log`): 4 clean files (`xlsx`, `pdf`, `png`, `csv`) passed to `QUEUED` with byte-exact `no-store` preview; all 13 malicious fixtures (spoofed PE, HTML polyglot, EICAR, 155 MiB zip-bomb, 5,050-entry member-bomb, VBA macro, external link, XML entity bomb, JS/OpenAction PDF, Launch/EmbeddedFile PDF, encrypted PDF, malformed PDF, 36 MP pixel-bomb) were `REJECTED` with `downstream_jobs=0` and preview blocked.

### 2.4 Capability Storage, SSE Isolation, Web BFF & Connected UI (`INV-10`, `AT-01`, `AT-40`) — PASS
- `services/core/internal/storage/capability.go`: HMAC-SHA256 capability tokens bound to `(op, tid, did, key, exp)` with `ValidateObjectKey` enforcing `tenants/<tid>/` prefix and rejecting traversal/control chars.
- `apps/web/app/api/storage/{upload,download}/[token]/route.ts`: Enforces OIDC session, `x-tenant`, Origin/CSRF (upload), 25 MiB cap, safe MIME allowlist, `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, `Content-Security-Policy: sandbox`, and `Cache-Control: private, no-store`.
- `apps/web/app/api/events/route.ts` & `services/core/internal/events/hub.go`: Tenant-scoped Redis PubSub (`pm:events:v1:<tenantId>`), verifies `ev.TenantID == tenantID`, aborts upstream on disconnect/tenant switch, clears cookie on 401.
- `apps/web/server/identity/index.ts`: Scopes `session.busy` to mutations while allowing concurrent read-only `serviceView` calls with pre/post session validity checks.
- `artifacts/verify/document-ingestion-ocr/`: `status: "passed"`, 0 axe-core WCAG 2.2 AA violations across 5 views (including `390x844` mobile), 0 console errors, capability upload tokens redacted (`/api/storage/upload/[redacted]`), all API responses `Cache-Control: private, no-store`, and `MODEL_MODE=stub` / `CALIBRATED_AUTO_ENABLED=false` honestly maintained with zero fabricated metrics.

---

## 3. Non-Blocking Advisories (Tracked for WP04+ / Closeout)

1. **Quarantine Preview Window (`services/core/internal/documents/documents.go:622,671`):** `getPreviewURL` and `DownloadContent` block `UPLOADING`, `REJECTED`, and `CANCELLED`, but currently allow downloading while a document is still in `QUARANTINED` (before scan passes) or `FAILED`. Although responses enforce `attachment`, `nosniff`, and `CSP: sandbox`, consider blocking `QUARANTINED` (and unscanned `FAILED`) with `409 DOCUMENT_NOT_PREVIEWABLE` in WP04 so unscanned bytes are never served to browsers.
2. **Untracked File Check (`docs/spec-data-pipeline.md`):** `git status --short` shows an untracked `docs/spec-data-pipeline.md`; confirm whether it should remain unstaged before creating the WP03 closeout commit.
3. **Checklist Closeout (`docs/release-checklist.md`):** `artifacts/verify/document-ingestion-ocr/test-results.json` reflects pre-closeout `pending_wp` rows for WP03 (`AT-01` documents, `AT-06`, `AT-31`, `AT-32`); update `docs/release-checklist.md` during WP03 closeout while keeping WP04–WP12 scenarios pending.
