# ADR-0003 Durable job ledger, transactional outbox, and quarantine scanning

Accepted for WP03 asynchronous processing and file quarantine.

PostgreSQL is the single source of truth for asynchronous jobs, attempts, outbox events, document upload states, and file scan verdicts. Redis and Celery provide at-least-once task transport only. Go Core never publishes to Redis before a SQL transaction commits and never crafts Celery wire frames directly.

## Decisions

1. **Transactional outbox and Go dispatcher:** Go Core commits domain transitions, `jobs`, `outbox_events`, and `audit_events` inside one `*db.TenantTx` transaction. `cmd/dispatcher` polls narrow `SECURITY DEFINER` discovery helpers (`pm_due_tenants`, `pm_job_tenant`, `pm_document_tenant`) granted only to `pharmamatch_login` without `BYPASSRLS`, claims due outbox rows per tenant with `FOR UPDATE SKIP LOCKED`, and publishes outside SQL locks to `POST /ai/v1/jobs/dispatch` using short-lived HS256 workload JWTs.
2. **Strict live-clock lease fencing:** Workers claim jobs via `POST /internal/v1/jobs/{jobId}/claim`, advancing `fence_token` and `attempt_count`. Every `heartbeat`, `complete`, `fail`, `scan-result`, and `quarantine-content` request locks the job row first (`SELECT ... FOR UPDATE`) and checks `lease_until > clock_timestamp()` alongside `fence_token`, `lease_owner`, and `state = 'RUNNING'`. Equality is treated as expired and returns `409 STALE_FENCE` with zero database writes even before the reconciler runs. `formal/tla/JobOutboxLeaseFencing.tla` formalizes these safety and liveness properties.
3. **Broker loss and worker crash recovery:** Celery uses a dedicated `noeviction` Redis broker (`broker`) separate from `cache`, with `task_acks_late=True`, `worker_prefetch_multiplier=1`, `visibility_timeout=600`, `result_backend=None`, and Celery business auto-retries disabled. The Go reconciler reclaims expired `RUNNING` leases, promotes due `RETRY_WAIT` jobs, and redrives unclaimed `PENDING` jobs after a grace window with cooldown so broker data loss after `outbox_events.status = 'PUBLISHED'` recovers cleanly.
4. **Private quarantine storage and isolated scanning:** MinIO (`minio:9000`) stays unexposed on the private Compose network. Go Core issues short-lived HMAC-SHA256 capability URLs (`PUT /api/v1/documents/upload/{token}`, `GET /api/v1/documents/download/{token}`) and streams bytes directly while enforcing the 25 MiB cap and computing server SHA-256. `worker-scan` fetches quarantined bytes through signed `GET /internal/v1/documents/{documentId}/quarantine-content` (no MinIO credentials in Python) and executes `sandbox_scanner.py` in a credential-free, network-disabled child process (`shell=False`, scrubbed environment, stdin streaming) before any parse or model job can exist.
5. **Tenant-scoped SSE projections:** `GET /api/v1/events` emits metadata-only events over per-tenant Redis pub/sub channels (`pm:events:v1:<tenantId>`) with per-connection write deadlines cleared and `Cache-Control: private, no-store`.

## Consequences

Workers remain stateless and replaceable without risking duplicate business commits. Rejected or malformed files terminate in quarantine with zero parser or model invocations. Preview downloads remain blocked for `UPLOADING`, `REJECTED`, and `CANCELLED` documents.
