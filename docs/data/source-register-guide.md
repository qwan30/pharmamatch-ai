# Source register and local CSV intake

The data profile permits only the four synthetic CSV fixtures pinned in `datasets/sources/registry.json`. Run from a checkout with the data environment installed. The isolated WP03 scanner must be present at `services/ai/pharmamatch/security/sandbox_scanner.py`. No source URL is fetched. The transport tests consume in-memory response sequences.

## Source inventory

| Source | Local input under `data/tests/fixtures/` | Scope |
|---|---|---|
| `synthetic_registration` | `registration.csv` | Synthetic grants including an incomplete pack. Original grant does not establish current regulatory validity. |
| `synthetic_correction` | `correction.csv` | Manufacturer revision and withdrawal with unknown effective date. |
| `synthetic_award` | `award.csv` | Historical synthetic award lines with prices, missing tax basis, missing pack, conflicting strength and cancellation. |
| `synthetic_rfq` | `rfq.csv` | Request with no supplier or award amount. |

The four synthetic sources permit local intake and processing. The synthetic review dates in this fixture policy are test metadata. No external source has a grant or verified coverage. The remaining nine register entries are inactive. DAV registration requires current correction and withdrawal evidence. A second independent, permitted procurement source is required for DAT-02. BHXH and individual hospital files require verification. MC-OCR would require a separate agreement and provides no B2B proof. Keep private documents, third-party sources and simulated Go events disabled until their respective authorization and integration requirements are met.

## Local verification

From the repository root with the data virtual environment active, run these commands in PowerShell.

```powershell
$env:PYTHONPATH = "data/src"
python -m pytest data/tests/acquisition data/tests/quality -q
python -m pharmamatch_data.sources.contracts
git diff --exit-code -- data/contracts/source.schema.json data/contracts/acquisition-receipt.schema.json
```

The contract tests independently compare the checked-in schemas to the runtime Pydantic definitions. Regenerate after an approved contract revision. To exercise the local storage API independently of Airflow, run the following with the same interpreter at the repository root.

```python
from pathlib import Path
from pharmamatch_data.acquisition import intake
from pharmamatch_data.normalization import normalize
from pharmamatch_data.quality.reports import write_source_reports
from pharmamatch_data.sources import load_registry

registry = load_registry()
store = Path(".local/source-example")
receipts = []
for name in ("registration", "correction", "award", "rfq", "award"):
    source = registry["synthetic_" + name]
    receipts.append(intake(source, Path("data/tests/fixtures") / (name + ".csv"), store))
batch = normalize(receipts, store)
write_source_reports(Path("artifacts/data/source-example"), receipts, batch)
print(batch.profile["input_rows"], batch.profile["accepted"], batch.profile["duplicates"])
```

This example reads five acquisitions of four CSV objects. The second award receipt must add seven duplicate occurrences and no logical rows. Compare the resulting `logical_sha256` with a run using only the first four receipts. Physical object SHA-256, policy version, receipt ID and source row ordinal remain distinct. File-level checks invalidate the entire batch on header drift or competing values for one revision. Record-level validation errors return a redacted disposition in `batch.rejected`. Partial publication requires its own explicit policy.

## Storage and review

- Intake checks the current policy before touching input, isolates the existing WP03 scanner in a credential-free subprocess, rejects suspect text, checks the exact source hash and installs immutable files using atomic hard links. Choose an access-controlled local filesystem with hard-link support. Rejected inputs never enter Bronze. A blocked file stays with its provider for a separate review.
- Bronze objects use `bronze/<source_id>/<sha256>/original.csv`. Each acquisition stores its own `receipts/<source_id>/<acquisition_id>.json`. Replays check current rights, receipt, object and hash. A newer policy supersedes prior grants. Keep the registry ordered by increasing version per source with no gaps. Add a new version to revoke a fixture. Do not rewrite historical decisions.
- The CSV dialect is UTF-8, comma-separated, fixed headers, ISO dates, timezone-aware observations, period decimals with at most six fractional digits and no thousands separator. Preserve leading zeros in identifiers. A source occurrence links to a one-based CSV record number including header row 1. The synthetic award key is kind, issuer, decision and native line ID. Revision is separate. No current state is inferred from absence.
- The fixture catalog join requires the synthetic registration to be known at observation time, a complete matching pack and exact attributes. Its `VERIFIED` status is an analytical fixture only. It cannot authorize a Go import, satisfy WP05/06, validate an actual SKU, approve a purchase or serve as an independently adjudicated benchmark label.
- Only an approved change in project policy and reviewed adapters can enable real intake. Before that work, record per-source permission evidence, host, export scope, completeness, access limits, schema, allowed actions, retention, expiry and revocation. Keep agreements and source data outside Git. Require manual review of uncertain de-identification. Real export evidence, source scheduling, supplier action and model transfer remain unavailable.
