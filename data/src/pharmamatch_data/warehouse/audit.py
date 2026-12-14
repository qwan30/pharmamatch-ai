import platform
import statistics
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path
from time import perf_counter_ns

import duckdb
import pyarrow.parquet as pq

from .feeds import digest, write_report


def audit(db: duckdb.DuckDBPyConnection, out: Path) -> None:
    with localcontext() as ctx:
        ctx.prec = 80
        _reconcile(db, out)
        _exports(db, out)
    _measure(db, out)
    lines = db.sql(
        "select award_key, source_id, acquisition_id, record_hash, content_sha256, "
        "source_record_key, evidence_refs, sku_id, identity_status, revision "
        "from fact_tender_award order by award_key"
    ).to_arrow_table()
    write_report(out / "lineage-report.json", {"records": lines.to_pylist()})
    known = db.execute("select count(*) from dim_manufacturer").fetchall()[0][0]
    missing = db.execute(
        "select count(*) from silver.observations where effective_date is null"
    ).fetchall()[0][0]
    write_report(
        out / "history-check.json",
        {"known_versions": known, "unknown_effective_rows": missing},
    )


def _reconcile(db: duckdb.DuckDBPyConnection, out: Path) -> None:
    selected = {}
    records = db.sql(
        "select * from silver.observations where kind='award' "
        "order by observed_at,source_id,content_sha256,source_record_key,record_hash"
    )
    for batch in records.to_arrow_reader(batch_size=4096):
        for row in batch.to_pylist():
            key = row["business_key"]
            if key not in selected or row["revision"] > selected[key]["revision"]:
                selected[key] = row
    payable = {k: v for k, v in selected.items() if v["status"] == "AWARDED"}
    observed = db.execute(
        "select business_key, revision, reported_value, derived_value from int_tender_current"
    ).fetchall()
    if len(observed) != len(payable):
        raise ValueError("Current award count disagrees with source")
    for key, revision, reported, derived in observed:
        src = payable[key]
        expected = None
        if (
            src["unit"] == "BOX"
            and src["currency"]
            and src["quantity"] is not None
            and src["unit_price"] is not None
        ):
            expected = src["quantity"] * src["unit_price"]
        if (revision, reported, derived) != (
            src["revision"],
            src["reported_value"],
            expected,
        ):
            raise ValueError("Current award does not reconcile")
    groups = defaultdict(list)
    for row in payable.values():
        if (
            row["identity_status"] == "VERIFIED"
            and row["sku_id"]
            and row["unit"] == "BOX"
            and row["pack_size"]
            and row["pack_size"] > 0
            and row["decision_date"]
            and row["tax_basis"] in {"NET", "GROSS"}
            and row["currency"] not in (None, "", "UNKNOWN")
            and row["unit_price"] is not None
        ):
            group = (
                row["source_id"],
                row["sku_id"],
                row["pack_size"],
                row["currency"],
                row["tax_basis"],
                row["decision_date"].replace(day=1),
            )
            price = (row["unit_price"] / row["pack_size"]).quantize(
                Decimal("0.000001"), ROUND_HALF_UP
            )
            groups[group].append(price)
    values = db.execute(
        "select source_id,sku_id,pack_size,currency,tax_basis,period_start,"
        "sample_count,median_price,iqr_price from mart_price_intelligence order by all"
    ).fetchall()
    if len(values) != len(groups):
        raise ValueError("Price cohort mismatch")
    for *key, count, median, iqr in values:
        prices = groups[tuple(key)]
        quartiles = (
            statistics.quantiles(prices, n=4, method="inclusive") if len(prices) > 1 else prices * 3
        )
        if (len(prices), statistics.median(prices), quartiles[2] - quartiles[0]) != (
            count,
            median,
            iqr,
        ):
            raise ValueError("Price arithmetic mismatch")
    write_report(
        out / "metric-reconciliation.json",
        {
            "current_lines": len(observed),
            "eligible_lines": sum(map(len, groups.values())),
            "groups": len(values),
            "prices": values,
        },
    )


def _exports(db: duckdb.DuckDBPyConnection, out: Path) -> None:
    from ..serving.analytics import EXPORTS

    evidence = {}
    for name in EXPORTS:
        path = out / "bi" / f"{name}.parquet"
        rows = pq.read_table(path)
        db.register("exported", rows)
        mismatch = db.execute(
            f"select count(*) from ((select * exclude(release_id) from exported except all select * from {name}) "
            f"union all (select * from {name} except all select * exclude(release_id) from exported))"
        ).fetchall()[0][0]
        db.unregister("exported")
        if mismatch:
            raise ValueError("BI extract differs from warehouse")
        evidence[name] = {"rows": len(rows), "sha256": digest(path)}
    write_report(
        out / "bi-metric-check.json",
        {"sql_parquet": evidence, "power_bi": "pending_environment"},
    )


def _measure(db: duckdb.DuckDBPyConnection, out: Path) -> None:
    report = {
        "processor": platform.machine(),
        "platform": platform.system(),
        "duckdb": duckdb.__version__,
        "cache": "warm",
        "queries": [],
    }
    for sql in [
        "select source_id, tax_basis, currency, count(*), sum(derived_value) from fact_drug_price group by all",
        "select * from mart_price_intelligence order by sample_count desc limit 20",
    ]:
        plan = db.execute("explain analyze " + sql).fetchall()
        samples = []
        for _ in range(5):
            start = perf_counter_ns()
            rows = db.execute(sql).fetchall()
            samples.append(perf_counter_ns() - start)
        report["queries"].append(
            {
                "sql": sql,
                "explain_analyze": plan,
                "rows_returned": len(rows),
                "elapsed_ns": samples,
                "median_ns": statistics.median(samples),
            }
        )
    write_report(out / "query-benchmark.json", report)
