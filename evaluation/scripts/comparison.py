"""Compare eight matching configurations on the pinned synthetic development corpus."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from uuid import uuid4

from rapidfuzz import fuzz, process

from datasets.generator import encode
from datasets.generator.groups import components, independent_counts
from evaluation.scripts.ablation_report import METHODS as VARIANTS
from evaluation.scripts.ablation_report import write_report
from evaluation.scripts.run_eval import ROOT, exact_predictions
from scripts.ci.component_proof import bootstrap_lower
from scripts.ci.release_gate import clopper_pearson_one_sided_lcb

CONFIG = ROOT / "evaluation/configs/comparison.yaml"
PINS = ROOT / "datasets/manifests/local-comparison.json"


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def load_corpus(root: Path) -> tuple[dict, dict]:
    pins = json.loads(PINS.read_bytes())
    manifest = json.loads((root / "manifest.json").read_bytes())
    if (
        pins["release_eligible"] is not False
        or manifest["release_eligible"] is not False
        or manifest["profile"] != "development"
        or manifest["holdout_status"] != "development_only"
        or sha(encode(manifest["files"])) != pins["dataset_sha256"]
    ):
        raise ValueError("comparison corpus manifest changed")
    tables = {}
    for name, pin in pins["files"].items():
        path = root / name
        if path.is_symlink() or path.is_junction() or manifest["files"][name] != pin:
            raise ValueError(f"unexpected corpus input: {name}")
        raw = path.read_bytes()
        if sha(raw) != pin:
            raise ValueError(f"corpus checksum changed: {name}")
        tables[name] = [json.loads(line) for line in raw.splitlines()]
    return pins, tables


def sku_fields(row: dict) -> dict:
    pack = row.get("pack") or {}
    return {
        "skuId": row.get("sku_id", ""),
        "skuCode": row.get("sku_id", ""),
        "brand": row.get("brand"),
        "dosageForm": row.get("dosage_form"),
        "route": row.get("route"),
        "releaseType": row.get("release_type"),
        "manufacturerCode": row.get("manufacturer"),
        "components": row.get("components"),
        "packOrderUnit": pack.get("orderUnit"),
        "packBaseUnit": pack.get("baseUnit"),
        "packBaseUnitsPerOrderPack": pack.get("baseUnitsPerOrderPack"),
        "status": "ACTIVE" if row.get("active") else "INACTIVE",
    }


class RetrievalIndex:
    def __init__(self, rows: list[dict], engine):
        self.engine = engine
        self.skus = {row["sku_id"]: sku_fields(row) for row in rows if row["active"]}
        self.text = {key: engine.sku_search_text(row) for key, row in self.skus.items()}
        self.folded_text = {
            key: engine.fold_vietnamese_for_retrieval(description)
            for key, description in self.text.items()
        }
        self.terms = defaultdict(list)
        self.dimensions = defaultdict(list)
        lengths = {}
        for key, description in self.text.items():
            tokens = engine.tokenize_for_bm25(description)
            lengths[key] = len(tokens)
            for term, count in Counter(tokens).items():
                self.terms[term].append((key, count))
            for index, value in enumerate(engine.build_dense_vector(description)):
                if value:
                    self.dimensions[index].append((key, value))
        mean = sum(lengths.values()) / len(lengths)
        self.length_factor = {
            key: 1.5 * (0.25 + 0.75 * length / mean) for key, length in lengths.items()
        }

    def rank(self, description: str) -> tuple[list[str], list[str], list[str]]:
        terms = self.engine.tokenize_for_bm25(description)
        bm25 = defaultdict(float)
        for term in sorted(set(terms)):
            postings = self.terms.get(term, ())
            idf = math.log1p(
                (len(self.skus) - len(postings) + 0.5) / (len(postings) + 0.5)
            )
            for key, tf in postings:
                bm25[key] += idf * tf * 2.5 / (tf + self.length_factor[key])
        dense = defaultdict(float)
        for index, query_weight in enumerate(
            self.engine.build_dense_vector(description)
        ):
            if query_weight:
                for key, document_weight in self.dimensions.get(index, ()):
                    dense[key] += query_weight * document_weight
        folded = self.engine.fold_vietnamese_for_retrieval
        fuzzy_hits = process.extract(
            folded(description),
            self.folded_text,
            scorer=fuzz.WRatio,
            limit=30,
            score_cutoff=35,
        )
        return (
            [key for _, _, key in fuzzy_hits],
            [
                key
                for key, score in sorted(
                    bm25.items(), key=lambda item: (-item[1], item[0])
                )[:50]
                if score > 0
            ],
            [
                key
                for key, score in sorted(
                    dense.items(), key=lambda item: (-item[1], item[0])
                )[:50]
                if score > 0.1
            ],
        )

    def compare(self, row: dict, exact: str | None, top_k: int, evaluate_gates) -> dict:
        query = " ".join(
            str(row[field])
            for field in ("description", "brand", "manufacturer")
            if row.get(field)
        )
        fuzzy, bm25, dense = self.rank(query)
        fused = defaultdict(float)
        for variant in (fuzzy, bm25, dense):
            for rank, key in enumerate(variant, start=1):
                fused[key] += 1 / (self.engine.RRF_K + rank)
        rrf = sorted(fused, key=lambda key: (-fused[key], key))
        limit = 3 / (self.engine.RRF_K + 1)
        scores = {
            key: 0.5 * self.engine.fuzzy_score(query, self.skus[key])
            + 0.5 * fused[key] / limit
            for key in fused
        }
        rerank = sorted(scores, key=lambda key: (-scores[key], key))
        observed = {**sku_fields(row), "evidenceSupported": True}
        gated = [
            key
            for key in rerank
            if evaluate_gates(observed, self.skus[key])["allPassed"]
        ]
        verified = [exact] if exact is not None else []
        return {
            "exact_only": verified,
            "fuzzy_only": fuzzy[:top_k],
            "bm25_only": bm25[:top_k],
            "dense_only": dense[:top_k],
            "hybrid_rrf": rrf[:top_k],
            "hybrid_rerank": rerank[:top_k],
            "hybrid_rerank_gates": gated[:top_k],
            "calibrated_policy": (verified + [key for key in gated if key != exact])[
                :top_k
            ],
        }


def metrics(records: list[dict]) -> dict:
    positive = [row for row in records if row["expected"] is not None]
    count = len(positive)
    return {
        "rows": len(records),
        "uniquely_matchable": count,
        "recall_at_k": sum(bool(row["rank"]) for row in positive) / count
        if count
        else None,
        "top_1": sum(row["rank"] == 1 for row in positive) / count if count else None,
        "mrr": sum(1 / row["rank"] for row in positive if row["rank"]) / count
        if count
        else None,
        "review_rows": sum(row["decision_path"] == "ABSTAIN" for row in records),
        "retrieved_without_unique_label": sum(
            bool(row["candidates"]) for row in records if row["expected"] is None
        ),
    }


def run(corpus: Path, output: Path) -> dict:
    if (
        os.getenv("MODEL_MODE", "stub") != "stub"
        or os.getenv("CALIBRATED_AUTO_ENABLED", "false") != "false"
    ):
        raise ValueError(
            "development comparison requires stub mode and disabled calibration"
        )
    sources = ROOT / "services" / "ai"
    sys.path.insert(0, str(sources))
    from pharmamatch.matching import engine
    from pharmamatch.matching.gates import evaluate_gates_from_dict

    config = json.loads(CONFIG.read_bytes())
    expected = {
        "suite": "matching-comparison",
        "profile": "development",
        "split": "test",
        "model_mode": "stub",
        "calibrated_auto_enabled": False,
        "release_eligible": False,
        "top_k": 10,
        "variants": list(VARIANTS),
    }
    if config != expected or type(config["top_k"]) is not int:
        raise ValueError("unexpected comparison configuration")
    pins, tables = load_corpus(corpus)
    membership = tables["membership.jsonl"]
    groups = components(membership)
    inputs, labels = tables["test/inputs.jsonl"], tables["test/labels.jsonl"]
    by_row = {item["row_id"]: item for item in labels}
    if (
        set(by_row) != {item["row_id"] for item in inputs}
        or set(by_row)
        != {item["row_id"] for item in membership if item["split"] == "test"}
        or len(by_row) != len(inputs)
        or len(by_row) != len(labels)
    ):
        raise ValueError("inconsistent test population")
    exact = exact_predictions(inputs, tables["catalog.jsonl"], tables["mappings.jsonl"])
    index = RetrievalIndex(tables["catalog.jsonl"], engine)
    all_rows = defaultdict(list)
    timings = []
    for item in inputs:
        row_id = item["row_id"]
        label = by_row[row_id]
        expected = label["expected_sku_id"]
        start = time.perf_counter_ns()
        predictions = index.compare(
            item, exact[row_id], config["top_k"], evaluate_gates_from_dict
        )
        timings.append(time.perf_counter_ns() - start)
        for variant, candidates in predictions.items():
            auto = (
                exact[row_id]
                if variant in {"exact_only", "calibrated_policy"}
                else None
            )
            rank = candidates.index(expected) + 1 if expected in candidates else None
            all_rows[variant].append(
                {
                    "row_id": row_id,
                    "component_id": groups[row_id],
                    "expected": expected,
                    "auto_eligible": label["auto_eligible"],
                    "rank": rank,
                    "case_type": label["case_type"],
                    "language": label["language"],
                    "noise": label["noise"],
                    "candidates": candidates,
                    "auto_sku": auto,
                    "decision_path": "VERIFIED_IDENTIFIER"
                    if auto is not None
                    else "ABSTAIN",
                }
            )
    decisions = {
        row_id: sku != by_row[row_id]["expected_sku_id"]
        or by_row[row_id]["auto_eligible"] is not True
        for row_id, sku in exact.items()
        if sku is not None
    }
    units, errors = independent_counts(membership, decisions)
    missed = sum(
        label["auto_eligible"] is True
        and label["expected_disposition"] == "AUTO_MATCHED"
        and exact[label["row_id"]] is None
        for label in labels
    )
    output.mkdir(parents=True, exist_ok=False)
    reports = {}
    for variant, rows in all_rows.items():
        slices = defaultdict(list)
        for row in rows:
            for axis in ("case_type", "language", "noise"):
                slices[f"{axis}:{row[axis]}"].append(row)
        reports[variant] = {
            "overall": metrics(rows),
            "slices": {name: metrics(items) for name, items in sorted(slices.items())},
        }
        (output / (variant + ".jsonl")).write_bytes(
            b"".join(encode(row) for row in rows)
        )
    ordered = sorted(timings)
    verified = len(decisions)
    result = {
        **config,
        "dataset_sha256": pins["dataset_sha256"],
        "test_files": pins["files"],
        "config_sha256": sha(CONFIG.read_bytes()),
        "runner_sha256": sha(Path(__file__).read_bytes()),
        "commit_sha": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "runtime_sha256": sha(
            (sources / "pharmamatch/matching/engine.py").read_bytes()
        ),
        "gates_sha256": sha((sources / "pharmamatch/matching/gates.py").read_bytes()),
        "data_lock_sha256": sha((ROOT / "data/uv.lock").read_bytes()),
        "model": engine.MATCH_MODEL_VERSION,
        "host": platform.system(),
        "provider_calls": 0,
        "tokens": 0,
        "compute_latency_ms": {
            label: ordered[math.ceil(q * len(ordered)) - 1] / 1_000_000
            for label, q in (("p50", 0.5), ("p95", 0.95))
        },
        "variants": reports,
        "decision_paths": {
            "VERIFIED_IDENTIFIER": {
                "decisions": verified,
                "errors": sum(decisions.values()),
                "missed_exact": missed,
                "precision": 1 - sum(decisions.values()) / verified
                if verified
                else None,
                "independent_components": units,
                "component_failures": errors,
                "cp95_lower": clopper_pearson_one_sided_lcb(units - errors, units)
                if units
                else None,
                "group_bootstrap_lower": bootstrap_lower(units, errors)
                if units
                else None,
            },
            "CALIBRATED_AUTO": {"decisions": 0, "precision": None},
        },
        "candidate_gate": "NOT_ELIGIBLE",
        "safety_verdict": "PASS" if verified and not errors and not missed else "FAIL",
    }
    (output / "manifest.json").write_bytes(encode(result))
    write_report(output, result, all_rows)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--corpus", type=Path, default=ROOT / "artifacts/data/development-v4"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "artifacts/eval/comparison" / uuid4().hex
    )
    args = parser.parse_args()
    verdict = run(args.corpus, args.output)
    print(
        json.dumps(
            {
                "output": str(args.output),
                "safety_verdict": verdict["safety_verdict"],
                "candidate_gate": verdict["candidate_gate"],
            }
        )
    )
    sys.exit(0 if verdict["safety_verdict"] == "PASS" else 1)
