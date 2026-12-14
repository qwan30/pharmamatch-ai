# Stale or corrupt catalog index

Keep `CALIBRATED_AUTO_ENABLED=false`. In **Catalog → Index**, record the active generation, last build, expected point count, and failure reason. Check Qdrant readiness and confirm that verified identifiers still resolve from current SQL records.

Use the authorized Rebuild action to create a separate generation from the current tenant snapshot. Check its point count, tenant filter, and sample SKU IDs and revisions. Activation belongs to Core after validation. Keep the prior verified generation available during the rebuild.

Verify that a failed or incomplete build leaves the prior generation active. Rematch affected unconsumed rows against the current catalog and review unexpected candidates. Run AT-34 in `tests/integration/test_wp05_matching.py` for the local drill.
