# Local performance measurements

Use synthetic data only. Start the seeded Compose project, keep stub mode enabled and leave calibrated decisions disabled. Keep other workloads stable. Record any development work running concurrently. The API read profile, local matching microbenchmark and document burst exercise different paths.

## API reads

With k6 on PATH, run `make load`. The harness prints a new folder under `artifacts/wp11/load/`. Run `python -m scripts.load.report <folder>` after completion. The report records the API image, input hashes, sample counts, per-stage percentiles and peak observed queue depth. Keep the raw host and k6 files. The short `make load LOAD_ARGS="--profile check"` profile is a wiring check and cannot produce the full report.

The full run warms up for two minutes with one client, increases to five and twenty clients for one minute each, holds twenty for ten minutes, exercises twenty-five for one minute and finishes with twenty clients for thirty minutes. Each stage allows six seconds for shutdown. Three local accounts alternate catalog, purchase order and inventory requests with a five-second pause per iteration. The resource monitor takes periodic snapshots. A zero queue sample cannot exclude a transient backlog between samples. Use this result only for the measured pacing, account pool, database size, image and host. It does not measure saturation or production availability.

## Matching

After `make dp-bootstrap` and generating the pinned development corpus used by `make eval-comparison`, run `make load-matching`. The benchmark loads the 5,000-SKU catalog once into memory. It sends a single synthetic row per invocation through the Python matching engine. The exact path requires the verified identifier to select the intended SKU. The hybrid path omits the identifier and requires candidates without automatic acceptance. Each path reports its first call separately and the nearest-rank p50 and p95 of 30 subsequent calls. Neither the local dense stub nor a warm Python process represents production inference, HTTP or external index latency.

## Document burst

Run `make load-workers` with the 13 services healthy. The harness submits three 100-row XLSX files and two five-page image PDFs simultaneously. It records the finalize acknowledgement and time to review or ready, polling every three seconds. Spreadsheet verification includes integer VND values and source anchors. The image-only cases exercise the low-quality OCR fallback in stub mode. Five files give a burst measurement, with no population p95 or legible-scan accuracy claim.
