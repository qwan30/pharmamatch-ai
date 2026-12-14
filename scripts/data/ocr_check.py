"""Check WP03/04 routing on the development validation cohort, without scoring OCR."""

import argparse
import hashlib
import io
import json
import os
import sys
from collections import Counter
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "artifacts/data/development-v4"
ROUTES = {
    "csv": ("SHEET",),
    "xlsx": ("SHEET",),
    "native": ("PDF_NATIVE",),
    "mixed": ("PDF_NATIVE", "PDF_OCR"),
    "scan": ("PDF_OCR", "PDF_OCR"),
    "photo": ("IMAGE_OCR",),
}
MIMES = {
    ".csv": "text/csv",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".png": "image/png",
    ".pdf": "application/pdf",
}


class ScanRejected(ValueError):
    def __init__(self, codes):
        super().__init__("scan rejected input")
        self.codes = codes


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def validation_files():
    from datasets.generator.documents import FORMATS
    from datasets.generator.records import BLOCKS, token

    for block, split in enumerate(BLOCKS):
        if split == "validation":
            for i, kind in enumerate(FORMATS):
                ext = {"photo": "png", "csv": "csv", "xlsx": "xlsx"}.get(kind, "pdf")
                yield f"documents/{token('artifact', block, i)}.{ext}", kind


def inventory(root, pin):
    path = root / "manifest.json"
    if path.is_symlink():
        raise ValueError("unsafe manifest")
    raw = path.read_bytes()
    if digest(raw) != pin:
        raise ValueError("manifest digest mismatch")
    meta = json.loads(raw)
    if (
        meta["classification"] != "SYNTHETIC"
        or meta["profile"] != "development"
        or meta["holdout_status"] != "development_only"
        or meta["release_eligible"] is not False
    ):
        raise PermissionError("development fixtures required")
    return meta["files"]


def checked_bytes(root, name, files):
    source = root / name
    if (
        name not in files
        or source.is_symlink()
        or source.parent.is_symlink()
        or source.resolve().parent != root.resolve() / "documents"
        or not 0 < source.stat().st_size <= 26_214_400
    ):
        raise ValueError("invalid document")
    raw = source.read_bytes()
    if digest(raw) != files[name]:
        raise ValueError("document checksum mismatch")
    return raw


def inspect_file(raw, name, kind, scan, parse):
    kwargs = {
        "data": raw,
        "filename": Path(name).name,
        "declared_mime": MIMES[Path(name).suffix],
    }
    receipt = scan(**kwargs)
    if receipt.verdict == "REJECTED":
        raise ScanRejected(receipt.reason_codes)
    if receipt.verdict != "CLEAN":
        raise ValueError("scan blocked input")
    routes = ROUTES[kind]
    if (
        receipt.server_sha256 != digest(raw)
        or receipt.size_bytes != len(raw)
        or receipt.page_count != len(routes)
        or receipt.detected_mime != kwargs["declared_mime"]
    ):
        raise ValueError("scan metadata mismatch")
    result = parse(
        **kwargs,
        document_id=str(uuid5(NAMESPACE_URL, name)),
        tenant_id=str(uuid5(NAMESPACE_URL, "synthetic-local")),
        run_id=str(uuid5(NAMESPACE_URL, digest(raw))),
        job_id=None,
        request_id="synthetic-route-validation",
        traceparent="",
    )
    observed = tuple((p.page_no, p.routing) for p in result.pages)
    if observed != tuple(enumerate(routes, 1)) or result.fallback_used:
        raise ValueError("unexpected routing or fallback")
    anchors = {a.evidence_id: a for a in result.evidence_anchors}
    if len(anchors) != len(result.evidence_anchors):
        raise ValueError("duplicate evidence")
    for a in anchors.values():
        if a.artifact_sha256 != receipt.server_sha256 or not 1 <= a.page_no <= len(
            routes
        ):
            raise ValueError("unbound evidence")
        if routes[a.page_no - 1] == "SHEET":
            if a.source_type != "SHEET" or not a.cell_ref:
                raise ValueError("missing sheet evidence")
        elif (
            routes[a.page_no - 1] != "PDF_NATIVE"
            or a.source_type != "PDF_TEXT"
            or not a.bbox_milli
        ):
            raise ValueError("unexpected page evidence")
    for row in result.rows:
        if not row.evidence_ids or not set(row.evidence_ids).issubset(anchors):
            raise ValueError("missing row evidence")
    for n, route in enumerate(routes, 1):
        if route.endswith("_OCR"):
            if result.extraction_status != "NEEDS_REVIEW" or not any(
                issue.code == "OCR_LOW_QUALITY"
                and issue.scope == f"page:{n}"
                and issue.severity == "BLOCKING"
                for issue in result.issues
            ):
                raise ValueError("OCR stub must abstain")
        elif not any(a.page_no == n for a in anchors.values()) or not result.rows:
            raise ValueError("readable page lacks evidence")
    return result


def check_controls(scan, parse):
    from openpyxl import Workbook

    blocked = {}
    for name, raw, code in (
        ("malformed.pdf", b"%PDF-1.7\n1 0 obj\n<< /Broken", "MALFORMED_PDF"),
        ("empty.csv", b"", "EMPTY_FILE"),
        ("forbidden.csv", b"MZ\x90\x00" + bytes(64), "MALWARE_DETECTED"),
    ):
        result = scan(data=raw, filename=name, declared_mime=MIMES[Path(name).suffix])
        if result.verdict != "REJECTED" or code not in result.reason_codes:
            raise ValueError("missing scan rejection")
        blocked[name] = code
    book = Workbook()
    book.active.append(["SKU", "Tên thuốc", "Quy cách", "Số lượng", "Đơn giá"])
    book.active.append(["SYN-1", "Synthetic 1", "Hộp 2", 3, "=D2*100"])
    buf = io.BytesIO()
    book.save(buf)
    result = inspect_file(buf.getvalue(), "formula.xlsx", "xlsx", scan, parse)
    if (
        result.extraction_status != "NEEDS_REVIEW"
        or len(result.rows) != 1
        or result.rows[0].unit_price_vnd is not None
        or "UNSUPPORTED_FORMULA" not in result.rows[0].issues
    ):
        raise ValueError("unsafe formula handling")
    return {"blocked": blocked, "formula": "UNSUPPORTED_FORMULA"}


def run(pin, dataset=CORPUS):
    if (
        os.getenv("MODEL_MODE", "stub") != "stub"
        or os.getenv("CALIBRATED_AUTO_ENABLED", "false") != "false"
    ):
        raise PermissionError("synthetic stub required")
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "services/ai"))
    from jsonschema import Draft202012Validator
    from pharmamatch.extraction.pipeline import run_extraction_pipeline
    from pharmamatch.security.sandbox_scanner import (
        SCANNER_VERSION,
        scan_bytes_isolated,
    )

    files = inventory(dataset, pin)
    schema = json.loads((ROOT / "contracts/schemas/document-ir.v1.json").read_bytes())
    validator = Draft202012Validator(
        schema, format_checker=Draft202012Validator.FORMAT_CHECKER
    )
    controls = check_controls(scan_bytes_isolated, run_extraction_pipeline)
    formats, routes, mismatches = Counter(), Counter(), Counter()
    records = []
    rejected = []
    for name, kind in validation_files():
        raw = checked_bytes(dataset, name, files)
        try:
            result = inspect_file(
                raw, name, kind, scan_bytes_isolated, run_extraction_pipeline
            )
        except ScanRejected as exc:
            rejected.append(
                {
                    "format": kind,
                    "input_sha256": digest(raw),
                    "codes": exc.codes,
                    "expected_pages": len(ROUTES[kind]),
                }
            )
            continue
        if not validator.is_valid(result.to_ir_json()):
            raise ValueError("invalid DocumentIR")
        if kind == "xlsx" and (
            not result.prompt_injection_flags
            or result.extraction_status != "NEEDS_REVIEW"
        ):
            raise ValueError("unflagged synthetic prompt injection")
        formats[kind] += 1
        routes.update(p.routing for p in result.pages)
        if kind not in ("scan", "photo") and len(result.rows) != 5:
            mismatches[kind] += 1
        records.append(
            {
                "format": kind,
                "input_sha256": digest(raw),
                "method": result.extraction_method,
                "routes": [p.routing for p in result.pages],
                "status": result.extraction_status,
                "rows": len(result.rows),
                "anchors": len(result.evidence_anchors),
                "issues": sorted({i.code for i in result.issues}),
            }
        )
    pages = routes.total() + sum(r["expected_pages"] for r in rejected)
    if len(records) + len(rejected) != 39 or pages != 60:
        raise ValueError("incomplete validation inventory")
    return {
        "profile": "local-synthetic",
        "split": "validation",
        "manifest_sha256": pin,
        "release_eligible": False,
        "model_mode": "stub",
        "ocr_accuracy": None,
        "gate": "routing-and-evidence",
        "routing_verdict": "BLOCK" if rejected else "PASS",
        "unexpected_rejections": rejected,
        "scanner_version": SCANNER_VERSION,
        "controls": controls,
        "formats": formats,
        "routes": routes,
        "row_count_mismatch_documents": mismatches,
        "records": records,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest-sha256", required=True, help="Trusted manifest.json SHA-256"
    )
    parser.add_argument("--dataset", type=Path, default=CORPUS)
    args = parser.parse_args()
    try:
        report = run(args.manifest_sha256, args.dataset)
    except (ValueError, OSError, KeyError, ImportError) as err:
        print(
            json.dumps({"status": "BLOCK", "error": type(err).__name__}),
            file=sys.stderr,
        )
        sys.exit(1)
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["routing_verdict"] == "PASS" else 1)
