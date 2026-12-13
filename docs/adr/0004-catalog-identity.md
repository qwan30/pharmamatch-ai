# ADR-0004 Exact commercial identity

Accepted for the WP02 local catalog.

A SKU identifies one synthetic commercial package within an organization. One revision captures its typed components, strengths and denominators, manufacturer, dosage form, route, release, brand, and ordered conversion to base units. Family, aliases and search similarity cannot establish equivalence. No clinical substitution is supported.

Core normalizes codes, whitespace, case and exact decimal strings before hashing the versioned tuple defined in [policy v1](../../contracts/identity-rules/policy-v1.json). Ingredient codes are immutable in the controlled taxonomy. Component order does not affect the signature. Tests use [shared synthetic vectors](../../contracts/identity-rules/shared-test-vectors.jsonl). Drafts have no signature. Unknown critical values prevent activation. The signature supports diagnostics. Typed data remains authoritative.

A correction keeps the prior snapshot and creates a new revision. Identity changes invalidate pending and verified aliases and mappings. Imports surface conflicts for review and never replace the existing identity. An approved alias has a single active target per supplier or tenant scope. The proposer cannot approve. An archive closes new use and leaves immutable evidence accessible.

In the same transaction, Core appends [SKU](../../contracts/events/catalog.sku.revised.v1.json) and [alias](../../contracts/events/catalog.alias.changed.v1.json) records to `catalog_events`. The event id is the deduplication key. Entity and version identify the change. An archive may refer to the same immutable revision at a higher aggregate version. These records contain identifiers and timestamps only. WP03 owns relay infrastructure. WP05 owns indexing, acknowledgements and generation recovery. Until then search uses current SQL data and verified identifiers.

## Consequences

The WP02 upload path accepts bounded base64 CSV or XLSX inside an authenticated request, with a 2 MiB decoded limit. It stores the upload as tenant evidence in PostgreSQL and validates the v1 template on finalize. Each explicitly confirmed chunk is atomic. The batch pins the checksum, mapping version and selected rows. Transport retries reuse the idempotency key and precondition. The next chunk uses the returned version and a fresh key. Expiring CSV exports run locally after commit, with actor and membership checks on retrieval. A repeated create request with the original key can restart a queued export after process interruption. Durable workers and signed object transfers belong to the later infrastructure stages.
