# PostgreSQL or Redis outage

Check Core liveness and readiness separately. Compare broker and cache health with `make health`. Record the earliest failure, affected request IDs, job stages, and last published outbox sequence.

For both Kubernetes environments, provision the `pm-queue` Secret with an authenticated `rediss` URL in `CELERY_BROKER_URL` and the issuing CA bundle in `BROKER_CA_PEM`. Use the server name covered by the certificate. Keep URL query parameters and alternate broker endpoints unset. Use separate credentials and `CACHE_CA_PEM` for Core. After certificate rotation, restart the affected workloads and check a synthetic task through completion. Never disable certificate verification to restore service.

Restore PostgreSQL connectivity first. Treat successful database commits as the source of record when the browser saw a timeout. Replay affected requests with their existing idempotency keys. Restore Redis cache and broker service, then allow the dispatcher to redrive durable jobs whose leases and states permit retry.

Reconcile outstanding outbox events, expired leases, and stock movements against balances. Verify current tenant permissions after cache recovery. On the isolated synthetic stack, run the broker-loss scenario in `make test-faults` and confirm stale fence rejection.
