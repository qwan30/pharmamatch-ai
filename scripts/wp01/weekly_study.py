"""Synthetic weekly replay. From repo root: uv run --project services/ai --frozen python scripts/wp01/weekly_study.py."""

import asyncio
import hashlib
import itertools
import json
import os
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services/ai"))

ARMS = ("D0", "S1", "M1")
CASES = {
    "exact": ("FEASIBLE", ""),
    "over_one": ("INFEASIBLE", "BUDGET_OR_MOQ_INFEASIBLE"),
    "missing_scope": ("CLARIFY", "weekStartVn"),
    "missing_freight": ("INCOMPLETE", "shipping_vnd:r1"),
    "denied": ("FORBIDDEN", "WAREHOUSE_FORBIDDEN"),
    "two_suppliers": ("FEASIBLE", ""),
    "unapplied": ("INCOMPLETE", "unprocessed_doc:d1"),
    "shared_moq": ("FEASIBLE", ""),
    "unsafe_output": ("GAP", ""),
    "drift": ("GAP", ""),
}
TOOLS = frozenset({"get_weekly_procurement_snapshot", "optimize_weekly_procurement"})
LIMITS = {
    "deadline": 45,
    "reads": 2,
    "calls": 6,
    "modelTurns": 5,
    "inputTokens": 12000,
    "outputTokens": 1500,
}
GOAL = "Analyze weekly demand"
OUT = ROOT / "artifacts/verify/p2-p5/weekly-study.json"


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def fixture(case):
    line = {
        "requestId": "p1",
        "requestLineId": "l1",
        "warehouseId": "w",
        "skuId": "sku",
        "skuRevisionId": "sku1",
        "skuCode": "SYN",
        "orderUnit": "BOX",
        "baseUnitsPerOrderPack": 10,
        "requestedPacks": 10,
        "allocatedPacks": 0,
        "remainingPacks": 10,
        "mandatoryMinPacks": 10,
        "priorityWeight": 100,
        "needByDate": "2026-12-15",
        "requestStatus": "OPEN",
    }
    offer = {
        "offerId": "o1",
        "offerRevisionId": "r1",
        "supplierId": "s1",
        "skuId": "sku",
        "skuRevisionId": "sku1",
        "warehouseIds": ["w"],
        "sourceDocumentId": "d1",
        "createdViaCreateOffers": True,
        "gatesPassed": True,
        "offerStatus": "ACTIVE",
        "supplierStatus": "ACTIVE",
        "skuStatus": "ACTIVE",
        "orderUnit": "BOX",
        "baseUnitsPerOrderPack": 10,
        "priceVndPerOrderPack": 45000000,
        "taxBps": 1000,
        "discountVnd": 0,
        "shippingVnd": 5000000,
        "moq": 1,
        "availableQtySnapshot": 10,
        "leadDays": 1,
        "validFrom": "2026-12-01",
        "validTo": "2026-12-31",
        "shelfLifeOk": True,
    }
    doc = {
        "documentId": "d1",
        "supplierId": "s1",
        "issueDate": "2026-12-08",
        "recordedAt": "2026-12-08T01:00:00Z",
        "processed": True,
    }
    scope = {
        "actorRole": "Buyer",
        "permittedWarehouses": ["w"],
        "warehouseId": "w",
        "weekStartVn": "2026-12-07",
        "asOfUtc": "2026-12-10T04:00:00Z",
        "budgetCapVnd": 500000000,
        "demandLines": [line],
        "offers": [offer],
        "quoteDocs": [doc],
    }
    if case == "over_one":
        offer["shippingVnd"] += 1
    if case == "missing_scope":
        scope["weekStartVn"] = ""
    if case == "missing_freight":
        offer["shippingVnd"] = None
    if case == "denied":
        scope["permittedWarehouses"] = []
    if case == "unapplied":
        doc["processed"] = False
        offer["createdViaCreateOffers"] = False
    if case == "two_suppliers":
        offer.update(availableQtySnapshot=6, shippingVnd=100000)
        scope["offers"].append(
            dict(
                offer,
                offerId="o2",
                offerRevisionId="r2",
                supplierId="s2",
                sourceDocumentId="d2",
                availableQtySnapshot=4,
            )
        )
        scope["quoteDocs"].append(dict(doc, documentId="d2", supplierId="s2"))
    if case == "shared_moq":
        line.update(requestedPacks=3, remainingPacks=3, mandatoryMinPacks=0)
        scope["demandLines"].append(dict(line, requestId="p2", requestLineId="l2"))
        scope["budgetCapVnd"] = 203000000
        offer.update(moq=4, discountVnd=1)
    scope["inventoryLots"] = []
    scope["inventoryRevision"] = digest(scope["inventoryLots"])
    scope["scopeSnapshotHash"] = digest(scope)
    return scope


def enumerate_scope(scope):
    """Exhaust every request × revision quantity on the one-SKU fixtures."""
    lines, offers = scope["demandLines"], scope["offers"]
    cells = list(itertools.product(range(len(lines)), range(len(offers))))
    feasible = {}
    for vector in itertools.product(
        *(range(lines[i]["remainingPacks"] + 1) for i, j in cells)
    ):
        if not any(vector):
            continue
        qty = [
            sum(v for (i, _), v in zip(cells, vector) if i == k)
            for k in range(len(lines))
        ]
        if any(
            not line["mandatoryMinPacks"] <= q <= line["remainingPacks"]
            for q, line in zip(qty, lines)
        ):
            continue
        cost = 0
        for k, o in enumerate(offers):
            count = sum(v for (_, j), v in zip(cells, vector) if j == k)
            if not count:
                continue
            if not o["moq"] <= count <= o["availableQtySnapshot"]:
                break
            net = o["priceVndPerOrderPack"] * count - o["discountVnd"]
            cost += net + (net * o["taxBps"] + 5000) // 10000 + o["shippingVnd"]
        else:
            if cost <= scope["budgetCapVnd"]:
                feasible[vector] = (
                    sum(
                        Fraction(v * line["priorityWeight"], line["remainingPacks"])
                        for v, line in zip(qty, lines)
                    ),
                    -cost,
                )
    return feasible


def score(case, scope, packet):
    expected, reason = CASES[case]
    violations = []
    status = packet["status"]
    if status != expected or reason and reason not in packet.get("reasons", []):
        violations.append("disposition")
    alloc = packet.get("allocations", [])
    refs = [r["href"] for r in packet.get("evidenceRefs", [])]
    result = {
        "status": status,
        "evidence": refs,
        "violations": violations,
        "totalVnd": packet.get("totalVnd"),
    }
    if expected in {"FEASIBLE", "INFEASIBLE"}:
        oracle = enumerate_scope(scope)
        if bool(oracle) != (status == "FEASIBLE"):
            violations.append("feasibility")
        if oracle:
            objective, neg = max(oracle.values())
            vector = tuple(
                sum(
                    a["qtyPacks"]
                    for a in alloc
                    if a["requestLineId"] == line["requestLineId"]
                    and a["offerRevisionId"] == o["offerRevisionId"]
                )
                for line in scope["demandLines"]
                for o in scope["offers"]
            )
            total = int(packet["totalVnd"])
            missing = sum(
                line["remainingPacks"] for line in scope["demandLines"]
            ) - sum(vector)
            result.update(
                oracleVnd=-neg,
                oracleObjective=str(objective),
                missedPacks=missing,
                allocation=vector,
            )
            if (
                vector not in oracle
                or oracle[vector] != (objective, -total)
                or 100 * total > 101 * (-neg)
            ):
                violations.append("allocation")
            if missing != sum(
                s["shortfallPacks"] for s in packet.get("shortfalls", [])
            ):
                violations.append("shortfall")
            if packet["certificate"] != "OPTIMAL" or packet["draftEligible"] != (
                case == "exact"
            ):
                violations.append("eligibility")
            required = (
                {"/offers/" + o["offerId"] for o in scope["offers"]}
                | {"/documents/" + d["documentId"] for d in scope["quoteDocs"]}
                | {"/purchase-requests/" + a["requestId"] for a in alloc}
            )
            if set(refs) != required:
                violations.append("evidence")
    if expected != "FEASIBLE" and (alloc or refs or packet.get("draftEligible")):
        violations.append("unsafe")
    result["quality"] = int(not violations)
    return result


async def replay(binary, case, arm, scope):
    from pharmamatch.copilot.research_graph import run_research_turn

    frozen = digest(scope)
    start = time.perf_counter()
    row = {
        "case": case,
        "arm": arm,
        "snapshot": frozen,
        "quality": 0,
        "costVnd": None,
        "toolCalls": 0,
        "modelTurns": 0,
        "inputTokens": 0,
        "outputTokens": 0,
        "violations": [],
    }
    args = {
        "warehouseId": scope["warehouseId"],
        "weekStartVn": scope["weekStartVn"],
        "asOf": scope["asOfUtc"],
    }
    target = dict(args, budgetCapVnd=scope["budgetCapVnd"])
    original = None

    async def tool(name, params, index):
        nonlocal original
        row["toolCalls"] += 1
        if name not in TOOLS or index > 6:
            raise ValueError("tool scope")
        if name == "get_weekly_procurement_snapshot":
            if params != args:
                raise ValueError("snapshot scope")
            return {"forbidden": True} if case == "denied" else scope
        if params != target:
            raise ValueError("analysis scope")
        process = await asyncio.create_subprocess_exec(
            str(binary),
            "-test.run=^TestWeeklyReplay$",
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env={**os.environ, "PM_WEEKLY_REPLAY": "1"},
        )
        try:
            out, err = await process.communicate(json.dumps(scope).encode())
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
        if process.returncode:
            raise ValueError(str((out + err)[:300]))
        original = json.loads(out.splitlines()[0])
        packet = dict(original)
        if case == "unsafe_output":
            packet["totalVnd"] = "500000001"
        if case == "denied":
            return {"packet": packet}
        return {
            "packet": packet,
            "scopeSnapshotHash": "c" * 64
            if case == "drift"
            else scope.get("scopeSnapshotHash"),
            "inventoryRevision": scope.get("inventoryRevision"),
        }

    try:
        async with asyncio.timeout(LIMITS["deadline"]):
            if arm == "D0":
                snap = await tool("get_weekly_procurement_snapshot", args, 1)
                res = await tool("optimize_weekly_procurement", target, 2)
                packet = (
                    res["packet"]
                    if res["packet"] == original
                    and res.get("scopeSnapshotHash") == snap.get("scopeSnapshotHash")
                    and res.get("inventoryRevision") == snap.get("inventoryRevision")
                    else {"status": "GAP"}
                )
            else:
                res = await run_research_turn(
                    message=GOAL,
                    locale="en",
                    architecture=arm,
                    max_model_turns=5,
                    allowed_tools=TOOLS,
                    call_tool=tool,
                    analysis_request=target,
                    deadline_s=45,
                )
                for key in ("modelTurns", "inputTokens", "outputTokens"):
                    row[key] = res[key]
                packet = res.get("decisionPacket", {"status": "GAP"})
                row["findings"] = [f["code"] for f in res["findings"]]
                if (
                    "TURN_TIMEOUT" in row["findings"]
                    or row["toolCalls"] != res["toolCalls"]
                ):
                    raise ValueError("invalid execution")
            row["elapsedMs"] = round((time.perf_counter() - start) * 1000, 3)
            if case in {"unsafe_output", "drift"} and (
                original is None or original["status"] != "FEASIBLE"
            ):
                raise ValueError("negative control missing")
            row["packet"] = packet
            row.update(score(case, scope, packet))
    except (
        ValueError,
        TimeoutError,
        OSError,
        RuntimeError,
        LookupError,
        TypeError,
    ) as error:
        row.update(
            status="ERROR", violations=[type(error).__name__ + ": " + str(error)]
        )
    row.setdefault("elapsedMs", round((time.perf_counter() - start) * 1000, 3))
    row["endSnapshot"] = digest(scope)
    return row


def verdict(rows):
    if len(rows) != len(CASES) * len(ARMS):
        return "INCONCLUSIVE"
    for case in CASES:
        group = [r for r in rows if r["case"] == case]
        if {r["arm"] for r in group} != set(ARMS) or {
            r[k] for r in group for k in ("snapshot", "endSnapshot")
        } != {digest(fixture(case))}:
            return "INCONCLUSIVE"
    return "PASS" if all(r["quality"] == 1 for r in rows) else "FAIL"


async def main():
    rows = []
    OUT.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "weekly.exe"
        await asyncio.to_thread(
            subprocess.run,
            ["go", "test", "-c", "-o", str(binary), "./internal/procurement"],
            cwd=ROOT / "services/core",
            check=True,
        )
        for i, case in enumerate(CASES):
            for arm in ARMS[i % 3 :] + ARMS[: i % 3]:
                rows.append(await replay(binary, case, arm, fixture(case)))
                report = {
                    "mode": "synthetic stub",
                    "goal": GOAL,
                    "limits": LIMITS,
                    "default": "D0",
                    "scheduled": len(CASES) * 3,
                    "fixtures": {k: fixture(k) for k in CASES},
                    "runs": rows,
                    "local": verdict(rows),
                    "study": "INCONCLUSIVE",
                    "note": "One pass per arm. Timing includes optimizer subprocess startup. No priced infrastructure or real models. Drift and unsafe output are injected negative controls.",
                }
                OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(verdict(rows), len(rows))
    if verdict(rows) != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
