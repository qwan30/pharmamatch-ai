# Schema map

| Area | Canonical evidence | Schema status |
|---|---|---|
| Synthetic matching fixtures | `datasets/fixtures/smoke/{train,calibration,validation,test}/inputs.jsonl` and labels | validated by dataset tests |
| Procurement cases | `datasets/procurement/schema.py` and `datasets/procurement/*.py` | typed Python dataclasses and leakage checks |
| Public intake | `evaluation/scripts/check_intake.py` | external proof directory required |
| Customer data | none confirmed in this checkout | unavailable |
