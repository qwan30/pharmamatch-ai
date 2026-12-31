# Data provenance

Measured from repository files under the listed audit roots. No file is called customer data without provenance evidence.

- Inventory files: 3216
- Synthetic-classified files: 294
- Test fixtures: 30
- Derived/cache files: 2798
- Unknown files: 94
- Confirmed customer records: 0

Included roots: datasets, data, evaluation, tests, contracts, docs/data, services, artifacts. Audit outputs are excluded from the record list to avoid self-hashing: artifacts/eval, artifacts/data-audit, artifacts/productionization, artifacts/ci. Candidate and excluded counts by root are recorded in `inventory.json`.

The canonical dataset manifest declares `synthetic_local_only`, `release_eligible: false`, zero human edges and documents, and no frozen holdout. Generated development and procurement manifests are recorded in `inventory.json` with their own hashes and remain synthetic-only. Unknown source records remain unknown and require rights review before use. Generated evidence artifacts remain on hold for external evaluation.
