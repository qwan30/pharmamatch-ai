"""Time the stub matching engine against the pinned development catalog."""

import hashlib
import json
import math
import os
import platform
import sys
import time
from uuid import uuid4

from evaluation.scripts.comparison import ROOT, load_corpus, sku_fields


def probe(engine, items, sku, exact):
    row = {
        "rowId": "benchmark",
        "rowRevisionId": "revision",
        "sourceRowKey": "sheet!R1",
        "brand": sku["brand"],
        "rawName": sku["brand"],
        "dosageForm": sku["dosageForm"],
        "route": sku["route"],
        "releaseType": sku["releaseType"],
        "ingredientsRaw": [item["ingredientCode"] for item in sku["components"]],
        "strengthRaw": [
            f"{item['amount']}{item['unit']}/{item['denominatorAmount']} {item['denominatorUnit']}"
            for item in sku["components"]
        ],
        "manufacturer": sku["manufacturerCode"],
        "packRaw": f"{sku['packOrderUnit']} {sku['packBaseUnitsPerOrderPack']} {sku['packBaseUnit']}",
        "evidenceIds": ["synthetic"],
    }
    if exact:
        row["supplierSku"] = sku["skuCode"]
    start = time.perf_counter()
    output = engine.match_document_rows(
        document_id="benchmark",
        run_id="benchmark",
        tenant_id="synthetic",
        policy_version="policy-v1",
        calibrated_auto_enabled=False,
        rows=[row],
        snapshot={"items": items},
    )
    elapsed = (time.perf_counter() - start) * 1000
    result = output["rows"][0]
    if exact:
        if (
            not result["usedExactFastPath"]
            or result["selectedSkuId"] != sku["skuId"]
            or result["decision"] != "AUTO_MATCHED"
        ):
            raise ValueError("exact fixture did not verify")
    elif (
        not result["usedSemanticRetrieval"]
        or not result["candidates"]
        or result["decision"] == "AUTO_MATCHED"
    ):
        raise ValueError("expected hybrid retrieval with abstention")
    return round(elapsed, 3)


def main():
    if (
        os.getenv("MODEL_MODE", "stub") != "stub"
        or os.getenv("CALIBRATED_AUTO_ENABLED", "false") != "false"
    ):
        raise ValueError("requires stub mode with calibration disabled")
    sys.path.insert(0, str(ROOT / "services/ai"))
    from pharmamatch.matching import engine

    pins, tables = load_corpus(ROOT / "artifacts/data/development-v4")
    items = [
        dict(
            sku_fields(row),
            skuRevisionId=row["sku_id"] + "-1",
            skuRevisionNo=1,
            identitySignature=hashlib.sha256(
                json.dumps(row, sort_keys=True).encode("utf-8")
            ).hexdigest(),
        )
        for row in tables["catalog.jsonl"]
    ]
    selected = [
        item
        for item in items
        if item["status"] == "ACTIVE"
        and item["packOrderUnit"] == "BOX"
        and item["packBaseUnit"] == "TABLET"
    ]
    if len(items) != 5000 or len(selected) < 31:
        raise ValueError("unexpected catalog")
    report = {
        "model": engine.MATCH_MODEL_VERSION,
        "calibrated_auto_enabled": False,
        "catalog": len(items),
        "dataset_sha256": pins["dataset_sha256"],
        "engine_sha256": hashlib.sha256(
            (ROOT / "services/ai/pharmamatch/matching/engine.py").read_bytes()
        ).hexdigest(),
        "cpu": platform.processor(),
        "os": platform.system(),
        "concurrency": 1,
        "scope": "One synthetic row per call, pinned in-memory catalog, local dense stub, no HTTP, database or Qdrant. First invocation per path and 30 subsequent samples, nearest-rank percentiles.",
    }
    for name, limit in (("exact", 150), ("hybrid", 1500)):
        values = [
            probe(
                engine, items, selected[i * (len(selected) - 1) // 30], name == "exact"
            )
            for i in range(31)
        ]
        warm = sorted(values[1:])
        p95 = warm[math.ceil(len(warm) * 0.95) - 1]
        report[name] = {
            "first_ms": values[0],
            "warm_ms": values[1:],
            "warm_p50_ms": warm[14],
            "warm_p95_ms": p95,
            "target_ms": limit,
            "within_budget": p95 <= limit,
        }
        print(name, values[0], p95, flush=True)
    folder = ROOT / "artifacts/wp11/load" / uuid4().hex
    folder.mkdir(parents=True)
    (folder / "matching.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print(folder, flush=True)
    return 0 if all(report[key]["within_budget"] for key in ("exact", "hybrid")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
