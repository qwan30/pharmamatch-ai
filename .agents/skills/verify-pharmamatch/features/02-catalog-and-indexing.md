# Catalog and indexing

Use `pnpm verify catalog-and-indexing --scope wp02-catalog` from the skill folder on a seeded local stack. Add `--locale en` for English. The default is Vietnamese.

The WP02 scope signs in through Keycloak, creates an active multi-component pack, rejects a duplicate verified identifier, edits and reads a historical revision, adds a supplier and an offer, compares prices, archives the SKU, resumes an interrupted XLSX import and downloads an authorized CSV. Inspect screenshots, browser checks, API responses, database invariants and test results under `artifacts/verify/catalog-and-indexing/`.

AT-11 and AT-34 indexing remain pending until WP05. Historical purchase orders and final allocation checks need WP07. The full journey stays disabled.
