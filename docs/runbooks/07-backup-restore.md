# Backup and restore drill

Record the backup time, PostgreSQL revision, application revision, object inventory, and expected recovery target. Keep backup files in restricted storage with the checksums. Start from a separately named, empty restore target with private endpoints and synthetic credentials.

On the local synthetic stack, run `make backup` and use the printed folder in `make restore-drill BACKUP=<folder>`. The drill starts a private Compose project, verifies PostgreSQL and MinIO, and stops the containers after the check. The separate drill volumes are retained. Check the report in `artifacts/wp12/drills/` for an empty `pending` list, distinct index generations for both organizations, two successful redrives, and a denied cross-tenant read. Stop on missing objects, inconsistent balances, unsafe roles, or an unexpected generation or job state.

Restore PostgreSQL first. Restore only the referenced object data from the same snapshot and verify every stored SHA-256. Validate tenant policies, audit history, and the ledger sum for each stock balance. Rebuild the catalog index from restored SQL through the authorized Core endpoint. Let the dispatcher reconcile durable outbox entries, expired leases, and eligible jobs against a fresh broker.

The drill tests login, catalog lookup, orders and stock on the restored target. Check the SQL document count and verified object inventory. Compare the elapsed restore time and snapshot age at drill start against the four-hour RTO and 24-hour RPO targets. A single local drill cannot prove a backup schedule or cloud recovery time. Production cutover requires separate authorization.
