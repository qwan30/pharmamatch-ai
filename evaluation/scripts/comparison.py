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
from evaluation.scripts.comparison_inputs import parse_text_row, verified_code_index
from evaluation.scripts.run_eval import ROOT
from scripts.ci.component_proof import bootstrap_lower
from scripts.ci.release_gate import clopper_pearson_one_sided_lcb

CONFIG = ROOT / "evaluation/configs/comparison.yaml"
PINS = ROOT / "datasets/manifests/local-comparison.json"


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def source_fingerprint(root: Path, files: tuple[str, ...]) -> str:
    return sha(encode({file: sha((root / file).read_bytes()) for file in files}))


def load_corpus(root: Path) -> tuple[dict, dict]:
    pins = json.loads(PINS.read_bytes())
    manifest = json.loads((root / "manifest.json").read_bytes())
    font = manifest["renderer"]["font_sha256"]
    expected = pins["dataset_by_font_sha256"].get(font)
    if (
        pins["release_eligible"] is not False
        or manifest["release_eligible"] is not False
        or manifest["profile"] != "development"
        or manifest["holdout_status"] != "development_only"
        or sha(encode(manifest["files"])) != expected
        or manifest["dataset_sha256"] != expected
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
    return {**pins, "dataset_sha256": expected}, tables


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
        self.skus = {
            row["sku_id"]: sku_fields(row)
            for row in sorted(rows, key=lambda row: row["sku_id"])
            if row["active"]
        }
        self.text = {key: engine.sku_search_text(row) for key, row in self.skus.items()}
        self.fuzzy_targets = {
            key: " ".join(
                engine.tokenize_for_bm25(
                    " ".join(
                        [row["brand"] or ""]
                        + [f"{c['amount']}{c['unit']}" for c in row["components"] or []]
                    )
                )
            )
            for key, row in self.skus.items()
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
        fuzzy_hits = process.extract(
            " ".join(terms),
            self.fuzzy_targets,
            scorer=fuzz.token_sort_ratio,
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

    def compare(
        self, parsed: dict, exact: str | None, top_k: int, evaluate_gates
    ) -> tuple[dict, list[str]]:
        query = parsed.get("rawName") or ""
        fuzzy, bm25, dense = self.rank(query) if query else ([], [], [])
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
        verified = (
            [exact]
            if exact is not None
            and exact in self.skus
            and self.passes_gates(parsed, exact, True, evaluate_gates)
            else []
        )
        gated = [
            key
            for key in rerank
            if key in verified
            or (key != exact and self.passes_gates(parsed, key, False, evaluate_gates))
        ]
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
        }, rerank

    def passes_gates(
        self, parsed: dict, key: str, verified: bool, evaluate_gates
    ) -> bool:
        candidate = self.skus[key]
        if verified:
            candidate = {
                **candidate,
                "verifiedIdentifiers": [parsed["supplierSku"]],
                "mappingVerified": True,
            }
        observed = self.engine.build_observed_for_candidate(
            parsed, candidate, exact_id_match=verified
        )
        return evaluate_gates(observed, candidate)["allPassed"]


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


def sliced_metrics(rows: list[dict]) -> dict:
    slices = defaultdict(list)
    for row in rows:
        for axis in ("case_type", "language", "noise"):
            slices[f"{axis}:{row[axis]}"].append(row)
    return {
        "overall": metrics(rows),
        "slices": {name: metrics(items) for name, items in sorted(slices.items())},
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

    config_raw = CONFIG.read_bytes()
    config = json.loads(config_raw)
    expected = {
        "suite": "matching-comparison",
        "profile": "development",
        "split": "test",
        "input_mode": "text-only-csv",
        "model_mode": "stub",
        "calibrated_auto_enabled": False,
        "release_eligible": False,
        "top_k": 10,
        "variants": list(VARIANTS),
    }
    if config != expected or type(config["top_k"]) is not int:
        raise ValueError("unexpected comparison configuration")
    runtime_sha256 = source_fingerprint(
        sources,
        (
            "pharmamatch/contracts/document_ir.py",
            "pharmamatch/matching/engine.py",
            "pharmamatch/matching/observations.py",
            "pharmamatch/parsers/money_and_fields.py",
            "pharmamatch/parsers/spreadsheet.py",
        ),
    )
    gates_sha256 = sha((sources / "pharmamatch/matching/gates.py").read_bytes())
    runner_sha256 = source_fingerprint(
        Path(__file__).parent,
        ("ablation_report.py", "comparison.py", "comparison_inputs.py"),
    )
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
    codes = verified_code_index(
        tables["mappings.jsonl"], engine.normalize_identity_text
    )
    index = RetrievalIndex(tables["catalog.jsonl"], engine)
    all_rows = defaultdict(list)
    oracle_rows = []
    exact = {}
    timings = []
    for item in inputs:
        row_id = item["row_id"]
        label = by_row[row_id]
        expected = label["expected_sku_id"]
        start = time.perf_counter_ns()
        parsed = parse_text_row(item["description"], item["supplier_code"])
        code = engine.normalize_identity_text(parsed.get("supplierSku"))
        predictions, reranked = index.compare(
            parsed,
            codes.get((item["supplier_id"], code)),
            config["top_k"],
            evaluate_gates_from_dict,
        )
        timings.append(time.perf_counter_ns() - start)
        exact[row_id] = next(iter(predictions["exact_only"]), None)
        observed = {**sku_fields(item), "evidenceSupported": True}
        oracle = [
            key
            for key in reranked
            if evaluate_gates_from_dict(observed, index.skus[key])["allPassed"]
        ][: config["top_k"]]
        case = {
            "row_id": row_id,
            "component_id": groups[row_id],
            "expected": expected,
            "auto_eligible": label["auto_eligible"],
            "case_type": label["case_type"],
            "language": label["language"],
            "noise": label["noise"],
        }
        oracle_rows.append(
            {
                **case,
                "candidates": oracle,
                "rank": oracle.index(expected) + 1 if expected in oracle else None,
                "decision_path": "ABSTAIN",
            }
        )
        for variant, candidates in predictions.items():
            auto = (
                exact[row_id]
                if variant in {"exact_only", "calibrated_policy"}
                else None
            )
            rank = candidates.index(expected) + 1 if expected in candidates else None
            all_rows[variant].append(
                {
                    **case,
                    "rank": rank,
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
        reports[variant] = sliced_metrics(rows)
        (output / (variant + ".jsonl")).write_bytes(
            b"".join(encode(row) for row in rows)
        )
    ordered = sorted(timings)
    verified = len(decisions)
    result = {
        **config,
        "dataset_sha256": pins["dataset_sha256"],
        "test_files": pins["files"],
        "config_sha256": sha(config_raw),
        "runner_sha256": runner_sha256,
        "commit_sha": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "runtime_sha256": runtime_sha256,
        "gates_sha256": gates_sha256,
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
    write_report(output, result, all_rows, oracle=sliced_metrics(oracle_rows))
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
