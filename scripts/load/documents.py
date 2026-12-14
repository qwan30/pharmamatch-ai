"""Measure five synthetic files through Core, scan and extraction to review."""

import hashlib
import io
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import uuid4

from openpyxl import Workbook
from PIL import Image, ImageDraw, ImageFont

from scripts.load.profile import sample
from tests.wp03_helpers import (
    ROOT,
    TENANT_A,
    api_request,
    capability_put,
    load_env,
    oidc_token,
)

MIME = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


def fixture(kind, tag):
    out = io.BytesIO()
    if kind == "xlsx":
        book = Workbook()
        sheet = book.active
        sheet.append(["Mã SP", "Tên sản phẩm", "Số lượng", "Đơn giá", "Thành tiền"])
        for n in range(1, 101):
            sheet.append(
                [f"SYN-{tag}-{n}", f"DEMO {tag} ITEM {n}", n, 95000, n * 95000]
            )
        book.save(out)
    elif kind == "pdf":
        pages = []
        font = ImageFont.load_default(size=24)
        for page in range(1, 6):
            image = Image.new("RGB", (900, 1200), "white")
            draw = ImageDraw.Draw(image)
            draw.text(
                (50, 40),
                f"SYNTHETIC QUOTE {tag}    Page {page}/5",
                fill="black",
                font=font,
            )
            draw.text(
                (50, 115),
                "Item code                     Qty              Price (VND)",
                fill="black",
                font=font,
            )
            for i in range(10):
                draw.text(
                    (50, 180 + 65 * i),
                    f"SYN-{page}-{i}                        10                   95000",
                    fill="black",
                    font=font,
                )
            pages.append(image)
        pages[0].save(out, format="PDF", save_all=True, append_images=pages[1:])
    else:
        raise ValueError("unsupported fixture")
    return out.getvalue()


def verify_extraction(kind, status, data, digest):
    rows = data["extractedRows"]
    if kind == "pdf":
        issues = {issue["code"] for issue in data["extractionSummary"]["issues"]}
        if (
            [p["routing"] for p in data["pages"]] != ["PDF_OCR"] * 5
            or rows
            or status != "NEEDS_REVIEW"
            or "OCR_LOW_QUALITY" not in issues
        ):
            raise ValueError(
                "expected five OCR routes and explicit abstention in stub mode"
            )
        return
    anchors = {
        a["evidenceId"]
        for a in data["evidenceAnchors"]
        if a["artifactSha256"] == digest
    }
    if len(rows) != 100 or sorted(r["qtyPacks"] for r in rows) != list(range(1, 101)):
        raise ValueError("missing or duplicate sheet rows")
    for row in rows:
        if (
            row["unitPriceVnd"] != "95000"
            or row["lineTotalVnd"] != str(95000 * row["qtyPacks"])
            or not row["evidenceIds"]
            or not anchors.issuperset(row["evidenceIds"])
        ):
            raise ValueError("spreadsheet values or anchors differ from source")


def prepare(token, kind):
    tag = uuid4().hex[:10]
    raw = fixture(kind, tag)
    digest = hashlib.sha256(raw).hexdigest()
    _, _, upload = api_request(
        "POST",
        "/api/v1/documents/upload-url",
        token=token,
        tenant=TENANT_A,
        expected_status=201,
        body={
            "filename": f"load-{tag}.{kind}",
            "contentType": MIME[kind],
            "sizeBytes": len(raw),
            "declaredType": "SUPPLIER_QUOTE",
            "clientSha256": digest,
        },
    )
    _, _, receipt = capability_put(upload["data"]["upload"], raw)
    if receipt["data"]["sha256"] != digest:
        raise ValueError("uploaded bytes differ")
    doc = upload["data"]["document"]
    return {
        "kind": kind,
        "sha256": digest,
        "bytes": len(raw),
        "id": doc["id"],
        "version": doc["version"],
        "trace_id": uuid4().hex,
    }


def process(token, record):
    path = "/api/v1/documents/" + record["id"]
    started = time.monotonic()
    _, headers, _ = api_request(
        "POST",
        path + "/finalize",
        token=token,
        tenant=TENANT_A,
        version=record["version"],
        trace_id=record["trace_id"],
        body={"sha256": record["sha256"], "allowDuplicate": False},
        expected_status=202,
    )
    record["ack_ms"] = round((time.monotonic() - started) * 1000, 2)
    record["traceparent"] = headers.get("traceparent")
    while time.monotonic() - started < 150:
        time.sleep(3)
        _, _, detail = api_request(
            "GET", path, token=token, tenant=TENANT_A, expected_status=(200, 429)
        )
        if "data" not in detail:
            record["rate_limited"] = record.get("rate_limited", 0) + 1
            continue
        state = detail["data"]["document"]["status"]
        record["state"] = state
        if state in ("FAILED", "CANCELLED", "REJECTED"):
            raise ValueError("processing failed")
        if state in ("NEEDS_REVIEW", "READY"):
            record["review_ms"] = round((time.monotonic() - started) * 1000, 2)
            _, _, response = api_request(
                "GET", path + "/extracted", token=token, tenant=TENANT_A
            )
            data = response["data"]
            verify_extraction(record["kind"], state, data, record["sha256"])
            record["verified_rows"] = len(data["extractedRows"])
            record["verified"] = True
            return
    raise TimeoutError("no review or ready status within 150 seconds")


def main():
    local = load_env()
    if local["PHARMAMATCH_OIDC_ISSUER"] != "http://127.0.0.1:8180/realms/pharmamatch":
        raise ValueError("local synthetic realm only")
    token = oidc_token("admin", local)
    target = ROOT / "artifacts/wp11/load" / uuid4().hex
    target.mkdir(parents=True)
    print(target, flush=True)
    files = [prepare(token, kind) for kind in ("xlsx", "pdf", "xlsx", "pdf", "xlsx")]
    report = {
        "files": files,
        "poll_seconds": 3,
        "mode": "stub",
        "samples": [sample()],
        "started": datetime.now(UTC).isoformat(),
    }
    with ThreadPoolExecutor(max_workers=5) as pool:
        work = [pool.submit(process, token, record) for record in files]
        while not all(job.done() for job in work):
            report["samples"].append(sample())
        for record, job in zip(files, work, strict=True):
            if error := job.exception():
                record["failure"] = type(error).__name__
    report["finished"] = datetime.now(UTC).isoformat()
    report["within_design_budgets"] = all(
        f.get("verified")
        and not f.get("rate_limited")
        and f["ack_ms"] <= 2000
        and f["review_ms"] <= (30000 if f["kind"] == "xlsx" else 90000)
        for f in files
    )
    (target / "workers.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    for job in work:
        job.result()
    return 0 if report["within_design_budgets"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
