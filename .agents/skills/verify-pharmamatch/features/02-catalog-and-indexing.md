# Catalog and indexing

Use `pnpm verify catalog-and-indexing --scope wp05-index` from the skill folder on a seeded local stack. Add `--locale en` for English. The default is Vietnamese.

The WP05 scope signs in through Keycloak, creates an active multi-component pack, rejects a duplicate verified identifier, edits and reads a historical revision, adds a supplier and an offer, compares prices, archives the SKU, resumes an interrupted XLSX import, downloads an authorized CSV, and verifies Qdrant catalog index status and generation rebuild on `/catalog` (`AT-11`, `AT-34`, `AT-01` vector isolation). Inspect screenshots, browser checks, API responses, database invariants, and test results under `artifacts/verify/catalog-and-indexing/` and `artifacts/wp05/`.

Historical purchase order snapshot checks need WP07 before closing the full journey.
