# Reproducing the synthetic evaluation

Use `MODEL_MODE=stub` and `CALIBRATED_AUTO_ENABLED=false`. The smoke baseline runs with `make eval`. For a local comparison run the following commands from the repository root.

```sh
make dp-bootstrap dataset dataset-verify
make eval-comparison
make eval-report RUN_ID=<directory-name-from-the-comparison>
```

Set `PM_VERIFY_COMPARISON` to the resulting `artifacts/eval/comparison/<run-id>/manifest.json` before `make test-e2e`. The registrar checks all 16 files in the checksum index before signing in. Those checksums detect changes to a local run. They carry no independent approval. A comparison can have no observed safety failures and still be ineligible because its data has already been used in development. Read the group counts next to the confidence bounds.

The main comparison passes the description and supplier code through the runtime CSV row parser. Supplier scope limits verified code lookup. The report includes a separate **Oracle-Structured Gates** diagnostic that uses the structured input fields on the same reranked candidates. Its results are in `metrics.json` and `per_slice.csv`. The CSV comparison measures row-text extraction and matching on synthetic data. AT-38 remains pending frozen evaluation.

## Public layout check

`make eval-public-layouts` downloads only pinned synthetic inputs and caches them locally. The source is [Hyperbots, Synthetic Varied Templates](https://huggingface.co/datasets/hyperbots-inc/synthetic-varied-templates/tree/a69449e18a4e6b542c810fa189ddca66885bb612), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The test uses the supplied clean and degraded variants of 30 quote, invoice and purchase order layouts. It checks whether the stub abstains safely on image-only inputs. It cannot establish OCR accuracy, catalog matching accuracy or independent human review. Keep this observed corpus out of the holdout.

## Private inventory check before the first freeze

Use a separate private directory outside this checkout and set `PM_EVAL_PROOF_DIR` to its absolute path. The scorer runs `make eval-check-intake` there by reference from the repository root. The command reads these four JSONL files and prints counts and SHA-256 digests only. Each record needs a unique `row_id` within its file. Use different ID namespaces for documents and matching inputs.

| File | Required contents | Input pin |
|---|---|---|
| `membership.jsonl` | Matching inputs across all four splits. Use exactly `row_id`, `split`, `component_id` and the nine [grouping fields](../datasets/generator/groups.py). Recompute connected components before scoring. | `split_membership_sha256` |
| `labels.jsonl` | One private label per test matching input. The scorer uses `expected_sku_id`, `auto_eligible` and critical conflict evidence. | `test_labels_sha256` |
| `documents.jsonl` | One inventory record per document with `row_id`, `split`, file `content_sha256`, `layout_template_id`, `template_group_id`, `document_group_id`, `near_duplicate_id` and `derivation_root_id`. | `document_inventory_sha256` |
| `reviews.jsonl` | Independently approved supplemental records linked to the corresponding test input or document by `row_id` and `content_sha256`. | `independent_review_sha256` |

Every review records `kind` (`HUMAN_MATCH` or `REVIEWED_DOCUMENT`), `classification=SYNTHETIC`, an opaque `author_id`, a distinct `reviewer_id`, `source`, `license`, `outcome=APPROVED` and `disagreement`. Use `NONE` for agreement. A `RESOLVED` disagreement requires a separate `adjudicator_id` and a nonempty `resolution`. The independent custodian must verify actual authorship, provenance and the document bytes before approving the hashes. Software can check consistency only.

The inventory check requires 100 independent human matching cases and 30 distinct reviewed layouts outside training, in addition to at least 12,000 generated inputs and 250 generated files covering 20 template groups. Preserve the [other sampling and quality requirements](../docs/plan/golden-dataset-plan.md). Passing this check neither creates a freeze nor authorizes calibration.

## Sealed rescore

After independent approval the protected job uses the four input pins, the sampling rule and the dataset digest to verify the first lock. It also checks the reviewed candidate configuration, runtime files, protected decision and safety ledgers, aggregate report and actual checkout. The [private proof action](../.github/actions/evaluation-proof/action.yml) places these outside the artifact directory. Both `make eval-sealed` and `make eval EVAL_SUITE=all SPLIT=test CONFIG=release` rescore this existing proof without calling a provider. Only a passing, independently pinned aggregate can be copied to `artifacts/eval/release-evidence.json`. Never substitute smoke or public observations for that bundle.
