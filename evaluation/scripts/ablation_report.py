"""Development evidence for the pinned eight-method comparison."""

import csv
import hashlib
import json
from pathlib import Path

METHODS = (
    "exact_only",
    "fuzzy_only",
    "bm25_only",
    "dense_only",
    "hybrid_rrf",
    "hybrid_rerank",
    "hybrid_rerank_gates",
    "calibrated_policy",
)
FILES = (
    "manifest.json",
    "metrics.json",
    "latency.json",
    "cost.json",
    "per_slice.csv",
    "errors.jsonl",
    "report.md",
    "ablation-8variants.md",
    *(name + ".jsonl" for name in METHODS),
)


def _digests(folder: Path):
    hashes = {}
    for name in FILES:
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("missing evidence file")
        with path.open("rb") as source:
            hashes[name] = hashlib.file_digest(source, "sha256").hexdigest()
    return hashes


def check_profile(manifest: dict):
    if (
        manifest.get("release_eligible") is not False
        or manifest.get("profile") != "development"
        or manifest.get("model_mode") != "stub"
        or manifest.get("calibrated_auto_enabled") is not False
        or manifest.get("candidate_gate") != "NOT_ELIGIBLE"
        or set(manifest["variants"]) != set(METHODS)
    ):
        raise ValueError("expected a development comparison")


def verified_manifest(folder: Path) -> bytes:
    index = folder / "checksums.json"
    if index.is_symlink() or not index.is_file():
        raise ValueError("missing comparison checksums")
    pinned = json.loads(index.read_bytes())
    raw = (folder / "manifest.json").read_bytes()
    if pinned != _digests(folder):
        raise ValueError("comparison file digest mismatch")
    if hashlib.sha256(raw).hexdigest() != pinned["manifest.json"]:
        raise ValueError("manifest changed during verification")
    check_profile(json.loads(raw))
    return raw


def read_report(folder: Path):
    verified_manifest(folder)
    return (folder / "report.md").read_text("utf-8")


def write_report(
    folder: Path, manifest: dict, ledgers: dict, *, oracle: dict | None = None
):
    check_profile(manifest)
    if (folder / "checksums.json").exists():
        raise FileExistsError("comparison already finalized")
    if json.loads((folder / "manifest.json").read_bytes()) != manifest:
        raise ValueError("comparison manifest changed")
    variants = manifest["variants"]
    fields = list(variants["exact_only"]["overall"])
    table = [
        "| Method | Top 1 | Recall at K | MRR | Review rows |",
        "|---|---:|---:|---:|---:|",
    ]
    with (
        (folder / "per_slice.csv").open("x", encoding="utf-8", newline="") as stream,
        (folder / "errors.jsonl").open("x", encoding="utf-8") as errors,
    ):
        writer = csv.DictWriter(stream, fieldnames=["method", "slice", *fields])
        writer.writeheader()
        for name in METHODS:
            result = variants[name]
            values = result["overall"]
            rows = ledgers[name]
            if len(rows) != values["rows"] or len({r["row_id"] for r in rows}) != len(
                rows
            ):
                raise ValueError("incomplete or duplicated ledger")
            numbers = [
                values[k] for k in ("top_1", "recall_at_k", "mrr", "review_rows")
            ]
            cells = ["—" if n is None else str(round(n, 5)) for n in numbers]
            table.append("| " + " | ".join([name, *cells]) + " |")
            for key, metrics in sorted(result["slices"].items()):
                writer.writerow({"method": name, "slice": key, **metrics})
            for row in rows:
                if row["auto_sku"] is not None and row["auto_sku"] != row["expected"]:
                    kind = "incorrect_auto"
                elif row["auto_sku"] is not None and row["auto_eligible"] is not True:
                    kind = "ineligible_auto"
                elif row["expected"] is not None and row["rank"] != 1:
                    kind = "retrieval_miss" if row["rank"] is None else "lower_rank"
                else:
                    continue
                errors.write(
                    json.dumps({"method": name, "row_id": row["row_id"], "kind": kind})
                    + "\n"
                )
        if oracle is not None:
            for key, metrics in sorted(oracle["slices"].items()):
                writer.writerow(
                    {"method": "oracle_structured_gates", "slice": key, **metrics}
                )
    exact = manifest["decision_paths"]["VERIFIED_IDENTIFIER"]
    summary = (
        "# Synthetic matching comparison\n\n"
        "**NOT_ELIGIBLE** · Development test split, stub mode, calibrated decisions disabled.\n\n"
        f"The verified identifier path made {exact['decisions']} decisions with {exact['errors']} errors "
        f"across {exact['independent_components']} independent groups. "
        f"The one-sided 95% Clopper–Pearson lower bound is {exact['cp95_lower']} "
        f"and the group bootstrap lower bound is {exact['group_bootstrap_lower']}. "
        "A missing bound indicates no independent decisions.\n\n"
        "Retrieval metrics use uniquely labeled rows. A lower rank is a retrieval error even if the system abstained. "
        "The policy row uses verified identifiers only for automatic decisions. "
        "Latency measures local comparison computation across all methods together.\n\n"
    )
    comparison = "\n".join(table) + "\n"
    metrics = {"variants": variants, "decision_paths": manifest["decision_paths"]}
    if oracle is not None:
        comparison = (
            "## End-to-End Extraction + Matching\n\n"
            "The CSV row parser receives the description and supplier code. Supplier scope "
            "only selects eligible code mappings. Automatic decisions require the "
            "verified identifier and all applicable identity gates.\n\n" + comparison
        )
        values = oracle["overall"]
        comparison += (
            "\n## Oracle-Structured Gates\n\n"
            "This diagnostic applies G02–G11 using structured catalog-like input fields "
            "on the same ranked candidates. It measures gate behavior given those fields.\n\n"
            "| Rows | Uniquely matchable | Top 1 | Recall at K | MRR |\n"
            "|---:|---:|---:|---:|---:|\n| "
            + " | ".join(
                "—" if values[k] is None else str(round(values[k], 5))
                for k in ("rows", "uniquely_matchable", "top_1", "recall_at_k", "mrr")
            )
            + " |\n"
        )
        metrics["oracle_structured_gates"] = oracle
    (folder / "ablation-8variants.md").write_text(
        "# Method comparison\n\n" + comparison, encoding="utf-8"
    )
    (folder / "report.md").write_text(summary + comparison, encoding="utf-8")
    for name, data in (
        ("metrics", metrics),
        ("latency", {"compute_latency_ms": manifest["compute_latency_ms"]}),
        ("cost", {k: manifest[k] for k in ("tokens", "provider_calls")}),
    ):
        (folder / (name + ".json")).write_text(
            json.dumps(data, indent=2) + "\n", encoding="utf-8"
        )
    (folder / "checksums.json").write_text(
        json.dumps(_digests(folder), indent=2) + "\n", encoding="utf-8"
    )
