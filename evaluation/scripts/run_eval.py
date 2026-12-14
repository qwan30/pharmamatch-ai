"""Score the offline verified-code baseline against synthetic development labels."""

import csv
import hashlib
import json
import os
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
FIELDS = (
    "brand",
    "components",
    "dosage_form",
    "route",
    "release_type",
    "manufacturer",
    "pack",
)
SMOKE = {
    "suite": "smoke",
    "split": "validation",
    "profile": "smoke",
    "config": "baseline-exact",
    "release_eligible": False,
}


def guard():
    expected = {
        "EVAL_SUITE": "smoke",
        "SPLIT": "validation",
        "CONFIG": "baseline-exact",
        "MODEL_MODE": "stub",
        "CALIBRATED_AUTO_ENABLED": "false",
    }
    if any(os.getenv(k, v) != v for k, v in expected.items()):
        raise PermissionError(
            "only smoke/validation/baseline-exact in stub mode with calibration off"
        )


def exact_predictions(inputs, catalog, mappings):
    by_id = {r["sku_id"]: r for r in catalog if r["active"] is True}
    codes = defaultdict(list)
    for m in mappings:
        if m["active"] is True and m["verified"] is True and m["supplier_code"]:
            codes[m["supplier_id"], m["supplier_code"]].append(m["sku_id"])
    output = {}
    for r in inputs:
        candidates = codes[r["supplier_id"], r["supplier_code"]]
        sku = by_id.get(candidates[0]) if len(candidates) == 1 else None
        matches = sku and all(r[k] and r[k] == sku[k] for k in FIELDS)
        output[r["row_id"]] = sku["sku_id"] if matches else None
    return output


def run(out: Path):
    guard()
    from datasets.generator import digest, encode

    config = (ROOT / "evaluation/configs/smoke.yaml").read_bytes()
    if json.loads(config) != SMOKE:
        raise ValueError("unexpected smoke configuration")
    src = ROOT / "datasets/fixtures/smoke"
    raw = (ROOT / "datasets/manifests/synthetic-dev.json").read_bytes()
    manifest = json.loads(raw)
    if (
        raw != (src / "manifest.json").read_bytes()
        or manifest["profile"] != "smoke"
        or manifest["classification"] != "SYNTHETIC"
        or manifest["release_eligible"] is not False
        or manifest["holdout_status"] != "development_only"
        or digest(encode(manifest["files"])) != manifest["dataset_sha256"]
        or manifest["files"]["membership.jsonl"] != manifest["split_membership_sha256"]
    ):
        raise ValueError("manifest drift")

    def load(rel):
        raw = (src / rel).read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest["files"][rel]:
            raise ValueError("input changed")
        return [json.loads(line) for line in raw.splitlines()]

    inputs = load("validation/inputs.jsonl")
    catalog = load("catalog.jsonl")
    mappings = load("mappings.jsonl")
    start = time.perf_counter_ns()
    predictions = exact_predictions(inputs, catalog, mappings)
    elapsed = time.perf_counter_ns() - start
    labels = load("validation/labels.jsonl")
    if (
        len(predictions) != len(inputs)
        or len(labels) != len(inputs)
        or set(predictions) != {label["row_id"] for label in labels}
    ):
        raise ValueError("missing or duplicate row")
    slices = defaultdict(
        lambda: {
            "rows": 0,
            "accepted": 0,
            "correct": 0,
            "unsafe": 0,
            "eligible": 0,
            "eligible_accepted": 0,
            "missed_exact": 0,
        }
    )
    errors = []
    for label in labels:
        rid = label["row_id"]
        actual = predictions[rid]
        exact = (
            label["auto_eligible"] is True
            and label["expected_disposition"] == "AUTO_MATCHED"
        )
        correct = actual is not None and actual == label["expected_sku_id"] and exact
        unsafe = actual is not None and not correct
        missed = exact and actual is None
        for key in ("overall", label["case_type"]):
            s = slices[key]
            s["rows"] += 1
            s["eligible"] += int(label["expected_sku_id"] is not None)
            s["eligible_accepted"] += int(
                actual is not None and label["expected_sku_id"] is not None
            )
            s["accepted"] += int(actual is not None)
            s["correct"] += int(correct)
            s["unsafe"] += int(unsafe)
            s["missed_exact"] += int(missed)
        if unsafe or missed:
            errors.append({"id": rid, "unsafe": unsafe, "missed_exact": missed})
    overall = slices.pop("overall")
    if not overall["eligible"] or not overall["rows"]:
        raise ValueError("empty evaluation cohort")
    metrics = {
        "verified_correct": overall["correct"],
        "unsafe_acceptance": overall["unsafe"],
        "missed_exact": overall["missed_exact"],
        "validation_rows": overall["rows"],
        "eligible_coverage": overall["eligible_accepted"] / overall["eligible"],
        "uniquely_matchable": overall["eligible"],
        "accepted": overall["accepted"],
    }
    run_id = uuid4().hex
    path = out / run_id
    path.mkdir(parents=True)
    result = {
        **SMOKE,
        "model_mode": "stub",
        "calibrated_auto_enabled": False,
        "run_id": run_id,
        "commit_sha": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "dataset_sha256": manifest["dataset_sha256"],
        "membership_sha256": manifest["split_membership_sha256"],
        "config_sha256": hashlib.sha256(config).hexdigest(),
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "metrics": metrics,
        "verdict": "PASS" if not errors and overall["correct"] else "FAIL",
    }
    with (path / "per_slice.csv").open("w", encoding="utf-8", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=["case_type", *overall])
        w.writeheader()
        for key, values in sorted(slices.items()):
            w.writerow({"case_type": key, **values})
    (path / "errors.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in errors), encoding="utf-8"
    )
    for key, value in (
        ("metrics", metrics),
        ("latency", {"batch_ns": elapsed}),
        ("cost", {"provider_calls": 0, "tokens": 0}),
    ):
        (path / f"{key}.json").write_text(
            json.dumps(value, indent=2) + "\n", encoding="utf-8"
        )
    (path / "report.md").write_text(
        f"# Synthetic validation smoke · {result['verdict']}\n\n"
        f"Verified {overall['correct']} exact matches across {overall['rows']} validation rows. "
        f"Unsafe decisions {overall['unsafe']}, missed exact {overall['missed_exact']}. "
        "All other rows go to review. This offline baseline cannot certify a release.\n",
        encoding="utf-8",
    )
    result["report_sha256"] = hashlib.sha256(
        (path / "report.md").read_bytes()
    ).hexdigest()
    (path / "manifest.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("use make eval with explicit environment variables")
    if tuple(os.getenv(key) for key in ("EVAL_SUITE", "SPLIT", "CONFIG")) == (
        "all",
        "test",
        "release",
    ):
        if not os.getenv("PM_EVAL_PROOF_DIR"):
            sys.exit("release evaluation requires a protected scorer bundle")
        from evaluation.scripts.run_sealed import main as verify_sealed

        verify_sealed()
        sys.exit(0)
    try:
        output = run(ROOT / "artifacts/eval")
    except PermissionError as exc:
        sys.exit(str(exc))
    print(json.dumps(output, indent=2))
    sys.exit(0 if output["verdict"] == "PASS" else 1)
