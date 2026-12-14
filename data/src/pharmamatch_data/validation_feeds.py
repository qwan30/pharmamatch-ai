"""Offline DAT-26 reconciliation. No network, tenant inputs or application commands."""

import argparse
import json
import re
from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
from datasets.generator.records import BLOCKS, encode, mapping, offer_revisions, product
from datasets.generator.scenarios import scenarios
from evaluation.scripts import run_eval

from .control import ROOT, canonical, sha
from .pipeline import provenance, silver, take_inputs
from .quality import digest as logical_digest
from .serving.analytics import EXPORTS
from .sources import check_rights
from .warehouse import build
from .warehouse.feeds import digest, write_report

SMOKE = ROOT / "datasets/fixtures/smoke"
TENANT = "synthetic-local"


def _workflows():
    for block, split in enumerate(BLOCKS):
        if split != "validation":
            continue
        sku = product(block, 0)
        item = mapping(block, 0, 0, sku)
        offer = offer_revisions(item, 0)[-1]
        _, flows = scenarios(block, sku, item["supplier_id"])
        for flow in flows:
            yield flow, sku, offer


def events() -> list[dict]:
    """Project only final simulated dispatches and accepted receipts, never payment."""
    source = list(_workflows())
    export_id = sha(b"".join(encode(flow) for flow, _, _ in source))
    rows = []
    for index, (flow, sku, offer) in enumerate(source):
        steps, expected = flow["steps"], flow["expected"]
        (line,) = flow["input"]["lines"]
        if (
            expected["payments"] != 0
            or line["sku_id"] != offer["sku_id"]
            or flow["input"]["supplier_id"] != offer["supplier_id"]
            or line["offer_revision_id"] != f"{offer['offer_id']}-{offer['revision']}"
            or offer["currency"] != "VND"
            or offer["price_basis"] != "NET"
        ):
            raise ValueError("invalid fixture offer")
        if not expected["dispatches"]:
            continue
        packs = line["qty_packs"]
        base = sku["pack"]["baseUnitsPerOrderPack"]
        received = 0
        facts = [("PO", packs, "DISPATCHED")]
        for step in steps:
            if step in {"receive_all", "receive_12", "receive_8", "race_receive_12_twice"}:
                qty = packs if step == "receive_all" else 8 if step == "receive_8" else 12
                received += qty
                facts.extend([("RECEIPT", qty, "ACCEPTED"), ("STOCK_IN", qty * base, "POSTED")])
            elif step == "invoice_qty_21":
                facts.append(("INVOICE", 21, "EXCEPTION"))
            elif step == "reconcile":
                facts.append(("INVOICE", received, "MATCHED"))
        if received * base != expected["stock_delta"] or received > packs:
            raise ValueError("unreconciled stock")
        for n, (kind, qty, state) in enumerate(facts):
            rows.append(
                {
                    "tenant_id": TENANT,
                    "export_id": export_id,
                    "event_id": f"{flow['scenario_id']}-{n}",
                    "event_type": kind,
                    "amount_vnd": qty * offer["price_vnd"] if kind in {"PO", "INVOICE"} else None,
                    "qty": qty,
                    "state": state,
                    "event_at": datetime(2026, 8, 15, tzinfo=UTC)
                    + timedelta(minutes=index, seconds=n),
                }
            )
    return rows


def measure(rows: list[dict]) -> dict:
    if not rows or logical_digest(rows) != logical_digest(events()):
        raise ValueError("events differ from sandbox scenarios")
    return {
        "event_counts": dict(Counter(row["event_type"] for row in rows)),
        "po_vnd": sum(row["amount_vnd"] for row in rows if row["event_type"] == "PO"),
        "received_packs": sum(row["qty"] for row in rows if row["event_type"] == "RECEIPT"),
        "stock_base_units": sum(row["qty"] for row in rows if row["event_type"] == "STOCK_IN"),
        "invoice_exceptions": sum(row["state"] == "EXCEPTION" for row in rows),
    }


def score(out: Path) -> list[dict]:
    """Only consume the fresh in-process scorer result. Cross-check exact eligibility from labels."""
    result = run_eval.run(out)
    if not re.fullmatch("[0-9a-f]{32}", result["run_id"]):
        raise ValueError("invalid smoke run")
    case = out / result["run_id"]
    pinned = json.loads((ROOT / "datasets/manifests/synthetic-dev.json").read_bytes())
    raw_labels = (SMOKE / "validation/labels.jsonl").read_bytes()
    if (
        not all(result.get(key) == val for key, val in run_eval.SMOKE.items())
        or result["verdict"] != "PASS"
        or result["model_mode"] != "stub"
        or result["calibrated_auto_enabled"] is not False
        or result["dataset_sha256"] != pinned["dataset_sha256"]
        or result["runner_sha256"] != digest(Path(run_eval.__file__))
        or sha(raw_labels) != pinned["files"]["validation/labels.jsonl"]
        or json.loads((case / "manifest.json").read_bytes()) != result
        or json.loads((case / "metrics.json").read_bytes()) != result["metrics"]
        or digest(case / "report.md") != result["report_sha256"]
    ):
        raise ValueError("invalid smoke provenance")
    labels = [json.loads(row) for row in raw_labels.splitlines()]
    eligible = sum(row["expected_sku_id"] is not None for row in labels)
    exact = sum(
        row["auto_eligible"] and row["expected_disposition"] == "AUTO_MATCHED" for row in labels
    )
    m = result["metrics"]
    if not 0 < exact <= eligible <= len(labels) or m != {
        "accepted": exact,
        "verified_correct": exact,
        "unsafe_acceptance": 0,
        "missed_exact": 0,
        "validation_rows": len(labels),
        "uniquely_matchable": eligible,
        "eligible_coverage": exact / eligible,
    }:
        raise ValueError("unreconciled smoke metrics")
    return [
        {
            "run_id": result["run_id"],
            "config_id": result["config"],
            "model_mode": result["model_mode"],
            "dataset_version": result["dataset_sha256"],
            "suite": result["suite"],
            "cohort": result["split"],
            "corpus_class": "SYNTHETIC",
            "metric": name,
            "numerator": numerator,
            "denominator": denominator,
            "metric_value": (Decimal(numerator) / denominator).quantize(Decimal("1e-12")),
            "verdict": result["verdict"],
        }
        for name, numerator, denominator in [
            ("eligible_coverage", m["accepted"], m["uniquely_matchable"]),
            ("verified_precision", m["verified_correct"], m["accepted"]),
            ("unsafe_share", m["unsafe_acceptance"], m["validation_rows"]),
        ]
    ]


def _inspect(folder: Path, events_expected: list, metrics: list) -> dict:
    table = json.loads((folder / "bi/export-manifest.json").read_bytes())["tables"]
    if set(table) != set(EXPORTS) or "fact_procurement_sim" in table:
        raise ValueError("private facts must not be exported")
    for path in (folder / "bi").glob("*.csv"):
        if TENANT.encode() in path.read_bytes():
            raise ValueError("tenant leaked into BI")
    with duckdb.connect(str(folder / "warehouse.duckdb"), read_only=True) as db:
        db.execute("set timezone='UTC'")
        simulated = db.sql("select * from fact_procurement_sim").to_arrow_table().to_pylist()
        if sorted(simulated, key=lambda r: r["event_id"]) != sorted(
            events_expected, key=lambda r: r["event_id"]
        ):
            raise ValueError("private event mismatch")
        actual = db.sql(
            "select metric,numerator,denominator,metric_value from mart_ai_performance order by metric"
        ).fetchall()
        if actual != sorted(
            (m["metric"], m["numerator"], m["denominator"], m["metric_value"]) for m in metrics
        ):
            raise ValueError("evaluation mart mismatch")
        sums = db.sql(
            "select currency,tax_basis,amount_basis,sum(award_value) from mart_award_lines group by all order by all"
        ).fetchall()
        tenders = {
            "lines": table["mart_award_lines"]["rows"],
            "values_by_basis": [[*row[:-1], str(row[-1])] for row in sums],
            "mart_sha256": {
                name: logical_digest(db.sql(f"select * from {name} order by all").fetchall())
                for name in EXPORTS
                if name not in {"mart_pipeline_operations", "mart_ai_performance"}
            },
        }
    return {"tenders": tenders, "simulation_rows": len(simulated)}


def run(out: Path) -> dict:
    run_eval.guard()
    info = provenance()
    check_rights(info)
    out.mkdir(parents=True, exist_ok=False)
    source = out / "silver"
    store = out / "intake"
    manifest = silver(take_inputs(store), store, source)
    build(source, out / "baseline", uuid4().hex)
    baseline = _inspect(out / "baseline", [], [])
    rows = events()
    simulation = measure(rows)
    metrics = score(out / "eval")
    enriched = out / "enriched-silver"
    enriched.mkdir()
    observations = "observations.parquet"
    (enriched / observations).write_bytes((source / observations).read_bytes())
    files = dict(manifest["files"])
    for name, batch in (("procurement_sim", rows), ("ai_evaluation", metrics)):
        file = enriched / f"{name}.parquet"
        pq.write_table(pa.Table.from_pylist(batch), file)
        files[file.name] = digest(file)
    snapshot = logical_digest(files)
    (enriched / "manifest.json").write_bytes(
        canonical(
            {
                **manifest,
                "files": files,
                "snapshot_id": snapshot,
            }
        )
    )
    check_rights(info)
    build(enriched, out / "enriched", uuid4().hex)
    after = _inspect(out / "enriched", rows, metrics)
    if baseline["tenders"] != after["tenders"] or info != provenance():
        raise ValueError("tender marts or configuration changed")
    report = {
        **info,
        "profile": "synthetic-validation",
        "release_eligible": False,
        "baseline": baseline,
        "enriched": after,
        "simulation": simulation,
        "snapshot_id": snapshot,
        "workflow_sha256": rows[0]["export_id"],
        "metrics": {row["metric"]: str(row["metric_value"]) for row in metrics},
        "eval_run_id": metrics[0]["run_id"],
        "manifest_sha256": {
            path.relative_to(out).as_posix(): digest(path)
            for path in (
                out / "baseline/warehouse-manifest.json",
                out / "enriched/warehouse-manifest.json",
                out / "eval" / metrics[0]["run_id"] / "manifest.json",
            )
        },
    }
    write_report(out / "reconciliation.json", report)
    return report


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    folder = ROOT / "artifacts/data/runs" / uuid4().hex / "dp05"
    print(json.dumps({"evidence": str(folder), **run(folder)}, indent=2))
