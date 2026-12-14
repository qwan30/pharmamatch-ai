# Procurement Intelligence Corpus & Provenance Register

This register governs all six corpora referenced by [the Multi-Agent Procurement Intelligence plan](../plan/multi-agent-procurement-intelligence.md). App defaults, CI workflows, and demo environments remain strictly **synthetic-only** (`MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false`). No restricted real-world source is authorized in this checkout.

## 1. Corpus Matrix & Verdicts

| Corpus | Provenance & Evidence Claim | Status | Blocking Prerequisites |
|---|---|---|---|
| `synthetic_regression` (WP11 baseline fixtures) | Existing WP01-WP12 CI, RBAC, UI, and WP11 synthetic evaluation fixtures under `datasets/` and `tests/`. Used exclusively for CI regression and offline development. | `PASS` (synthetic CI scope) | Keep separated from AT-38 independent held-out evaluation. |
| `synthetic_regression` (AT-38 human held-out slice) | Must contain >=100 independently human-authored composite cases and >=30 unseen layout templates outside training and outside the 12,000 generated rows / 250 synthetic files. External proof directory pinned via `PM_EVAL_PROOF_DIR`. | `PENDING` | Human authoring outside checkout, independent adjudicator review, `make eval-check-intake` on `PM_EVAL_PROOF_DIR`. |
| `simulated_business` (`simulated-business-v1`) | Deterministic weekly 500,000,000 VND simulated benchmark corpus (`datasets/procurement/`): 200 independent 9-axis blocks across `train` (100), `calibration` (30), `validation` (30), `test` (40), exact 60/10/10/10/10 strata balance, checked by reference optimizer + brute-force verification. | `PASS` (corpus build & sealing; real-model & crossover execution `PENDING`) | Isolated offline model execution only under research runner (`CALIBRATED_AUTO_ENABLED=false`). |
| `real_registration_award` | Official Drug Administration registration exports (`dichvucong.dav.gov.vn`) and independent public procurement award tables for entity matching and historical award price context. Target DP06 conditional scale: 50,000 registration rows, 100,000 award lines. | `PENDING` | Written acquisition & retention authorization, terms/revision/withdrawal tracking, isolated offline storage outside Git, independent medical/domain review. |
| `real_procurement_docs` | Authentic B2B pharmaceutical quotes, POs, or invoices grouped by issuer and document class for OCR, extraction, and grounded verification. Target DP06 conditional scale: 200-500 files, 300 independent region-checked pages. Patient PHI, payment accounts, and personal contacts strictly out of scope. | `PENDING` | Per-issuer & per-document-class authorization, formal de-identification sign-off, encrypted storage outside Git, scope waiver from synthetic-only for offline evaluation harness only. |
| `derived_challenge` & `temporal_holdout` | Derived perturbation suites and time-stamped post-lock holdout splits preserving derivation provenance and distinguishing seen vs. unseen source groups. | `PENDING` | Signed source provenance pin and post-candidate-lock temporal observation window. |

## 2. DP01-DP06 Governance Policy Per Authorized Source

Before any real or derived source transitions from `PENDING` to `AUTHORIZED`, its register record MUST freeze all fields below:

1. **Rights & Access Scope**: `acquisition_right`, `storage_retention_days`, `local_processing_allowed`, `remote_model_egress_allowed` (default `false` across logs, traces, and caches), `raw_derived_redistribution`, and `result_sharing_scope`.
2. **Cryptographic Pinning**: Canonical URL or offline donor batch ID, snapshot version/timestamp (`UTC`), license/terms hash, `SHA-256` digest, access control list, revocation & purge workflow, and downstream derived artifact IDs.
3. **Accounting Counters**: Track received, deduplicated, revisioned, labelable, and eligible records separately. If authorization, real source volume, or cluster statistical power is missing, report `PENDING` or `INCONCLUSIVE` rather than substituting synthetic scores.

## 3. Sealing & Lineage Compatibility (WP11 <-> `wf-research`)

1. **Native 4-Split Integrity**: `datasets.generator.groups.components` verifies connected components over all nine anti-leakage axes (`product_family_id`, `supplier_id`, `supplier_group_id`, `layout_template_id`, `template_group_id`, `document_group_id`, `content_sha256`, `near_duplicate_id`, `derivation_root_id`) across `train`, `calibration`, `validation`, and `test`, including rejection/abstention rows. Missing keys or cross-split overlaps fail before export.
2. **Research `lineage.tsv` Export**: After passing 4-split integrity, `datasets/procurement/lineage.py` writes `lineage.tsv` mapping `train -> train_dev`, `calibration -> calibration_val`, `validation -> calibration_val`, and `test -> sealed_heldout` with `usage_role=unit`. Role distinction between calibrator fit (`calibration`) and operating-point selection (`validation`) remains preserved in the native manifest. Shared catalog state (`catalog_pin.json`) is recorded externally as `shared_context` context, never as an independent sampling unit.
3. **AT-38 Separation**: AT-38 preserves the native 4-split contract and validates `PM_EVAL_PROOF_DIR` (`membership.jsonl`, `labels.jsonl`, `documents.jsonl`, `reviews.jsonl`) exclusively through `evaluation/scripts/check_intake.py` (`make eval-check-intake`), strictly outside the Git checkout.
4. **Sealed Release & Anti-Leakage**: `datasets/procurement/leakage.py` enforces zero `test` overlap with `dev_inspected_ids.json`, zero future-dated quotes relative to `as_of_utc` / `Asia/Ho_Chi_Minh`, and zero gold/oracle/axis metadata inside public case inputs (`inputs.jsonl`).
