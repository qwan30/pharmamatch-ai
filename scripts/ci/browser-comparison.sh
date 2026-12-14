#!/usr/bin/env bash
set -euo pipefail
: "${GITHUB_ENV:?Expected the private job environment file}"
export MODEL_MODE=stub CALIBRATED_AUTO_ENABLED=false
make dp-bootstrap dataset
run_id=$(python3 -c 'import uuid; print(uuid.uuid4().hex)')
folder="artifacts/eval/comparison/$run_id"
uv run --project data --frozen --no-sync python -m evaluation.scripts.comparison --output "$folder"
make eval-report RUN_ID="$run_id"
printf 'PM_VERIFY_COMPARISON=%s/manifest.json\n' "$folder" >> "$GITHUB_ENV"
