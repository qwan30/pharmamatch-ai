import csv
import unicodedata
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

from ...warehouse.feeds import digest, write_report

EXPORTS = (
    "dim_date",
    "mart_overview",
    "mart_price_intelligence",
    "mart_supplier_intelligence",
    "mart_regional_procurement",
    "mart_data_quality",
    "mart_identity_coverage",
    "mart_ai_performance",
    "mart_pipeline_operations",
    "mart_award_lines",
)


def csv_value(value):
    if isinstance(value, str):
        normalized = unicodedata.normalize("NFKC", value).lstrip()
        if normalized.startswith(("=", "-", "+", "@")) or value.startswith(("\r", "\n", "\t")):
            return "'" + value
    return value


def export(db: duckdb.DuckDBPyConnection, out: Path, release_id: str, snapshot_id: str) -> dict:
    out.mkdir()
    report = {
        "release_id": release_id,
        "snapshot_id": snapshot_id,
        "classification": "SYNTHETIC",
        "notice": "Historical synthetic awards only. No delivery, payment or offer.",
        "tables": {},
        "as_of": db.execute("select max(observed_at) from silver.observations").fetchall()[0][0],
    }
    for name in EXPORTS:
        result = db.sql(f"select ? as release_id, * from {name} order by all", params=[release_id])
        types = {field[0]: str(field[1]) for field in result.description}
        rows = result.to_arrow_table()
        parquet = out / f"{name}.parquet"
        pq.write_table(rows, parquet)
        csv_path = out / f"{name}.csv"
        with csv_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(types)
            for batch in rows.to_batches(max_chunksize=4096):
                for row in batch.to_pylist():
                    writer.writerow([csv_value(value) for value in row.values()])
        report["tables"][name] = {
            "schema": types,
            "rows": len(rows),
            "files": {parquet.name: digest(parquet), csv_path.name: digest(csv_path)},
        }
    write_report(out / "export-manifest.json", report)
    return report
