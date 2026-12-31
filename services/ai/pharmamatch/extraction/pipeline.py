from __future__ import annotations

import hashlib
from pathlib import Path

from pharmamatch.clients.core_internal import CoreInternalProtocol
from pharmamatch.contracts.document_ir import (
    DEFAULT_PROMPT_VERSION,
    DEFAULT_STUB_MODEL_VERSION,
    PARSER_VERSION,
    EvidenceAnchorData,
    ExtractedHeaderData,
    ExtractedRowData,
    ExtractionIssueData,
    ExtractionOutput,
)
from pharmamatch.parsers.pdf_and_image import parse_image, parse_pdf
from pharmamatch.parsers.spreadsheet import parse_csv, parse_xlsx
from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.providers.model_gateway import (
    run_bounded_fallback,
    run_real_structured_extraction,
)


def _detect_format(data: bytes, filename: str, declared_mime: str) -> str:
    ext = Path(filename).suffix.lower()
    mime = declared_mime.split(";", 1)[0].strip().lower()
    if data.startswith(b"%PDF-") or ext == ".pdf" or mime == "application/pdf":
        return "pdf"
    if (
        data.startswith((b"PK\x03\x04", b"PK\x05\x06"))
        or ext == ".xlsx"
        or "spreadsheetml" in mime
    ):
        return "xlsx"
    if (
        data.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff"))
        or ext in (".png", ".jpg", ".jpeg")
        or mime.startswith("image/")
    ):
        return "image"
    return "csv"


def _verify_evidence_coverage(
    *,
    header: ExtractedHeaderData,
    rows: list[ExtractedRowData],
    anchors: list[EvidenceAnchorData],
    issues: list[ExtractionIssueData],
) -> None:
    known_ids = {a.evidence_id for a in anchors}
    header.evidence_ids = [eid for eid in header.evidence_ids if eid in known_ids]
    for row in rows:
        valid_ids = [eid for eid in row.evidence_ids if eid in known_ids]
        row.evidence_ids = valid_ids
        has_observed_value = any(
            v is not None
            for v in (
                row.raw_name,
                row.supplier_sku,
                row.unit_price_vnd,
                row.qty_packs,
                row.line_total_vnd,
            )
        )
        if has_observed_value and not valid_ids:
            if "EVIDENCE_MISSING" not in row.issues:
                row.issues.append("EVIDENCE_MISSING")
            issues.append(
                ExtractionIssueData(
                    code="EVIDENCE_MISSING",
                    severity="BLOCKING",
                    scope=f"row:{row.ordinal}",
                    message=f"Row {row.ordinal} has extracted values without verified evidence anchor",
                )
            )


def run_extraction_pipeline(
    *,
    data: bytes,
    document_id: str,
    run_id: str,
    tenant_id: str,
    job_id: str | None,
    filename: str,
    declared_mime: str,
    request_id: str,
    traceparent: str,
    core: CoreInternalProtocol | None = None,
    simulate_fault: str | None = None,
    cfg: AIRuntimeConfig | None = None,
) -> ExtractionOutput:
    runtime_cfg = cfg or AIRuntimeConfig.from_env()
    artifact_sha256 = hashlib.sha256(data).hexdigest()
    fmt = _detect_format(data, filename, declared_mime)

    page_pngs: dict[int, bytes] = {}
    if fmt == "xlsx":
        method = "XLSX_DETERMINISTIC"
        header, pages, rows, anchors, issues, warnings, doc_injections = parse_xlsx(
            data=data, artifact_sha256=artifact_sha256, filename=filename
        )
    elif fmt == "pdf":
        (
            method,
            header,
            pages,
            rows,
            anchors,
            issues,
            warnings,
            doc_injections,
            page_pngs,
        ) = parse_pdf(
            data=data,
            artifact_sha256=artifact_sha256,
            filename=filename,
            cfg=runtime_cfg,
        )
    elif fmt == "image":
        method = "IMAGE_OCR_PADDLE"
        (
            header,
            pages,
            rows,
            anchors,
            issues,
            warnings,
            doc_injections,
            page_pngs,
        ) = parse_image(
            data=data,
            artifact_sha256=artifact_sha256,
            filename=filename,
            cfg=runtime_cfg,
        )
    else:
        method = "CSV_DETERMINISTIC"
        header, pages, rows, anchors, issues, warnings, doc_injections = parse_csv(
            data=data, artifact_sha256=artifact_sha256, filename=filename
        )

    model_version = DEFAULT_STUB_MODEL_VERSION
    prompt_version = DEFAULT_PROMPT_VERSION
    repair_attempts = 0
    fallback_used = False
    budget_exhausted = False
    incomplete = False

    if runtime_cfg.is_real and fmt in {"pdf", "image"} and anchors and not rows:
        real_out = run_real_structured_extraction(
            cfg=runtime_cfg,
            core=core,
            tenant_id=tenant_id,
            document_id=document_id,
            job_id=job_id,
            run_id=run_id,
            filename=filename,
            anchors=anchors,
            default_doc_type=header.document_type,
            page_image_bytes=page_pngs.get(1),
            request_id=request_id,
            traceparent=traceparent,
        )
        gw = real_out.gateway
        model_version = gw.model_version
        prompt_version = real_out.prompt_version
        repair_attempts = gw.repair_attempts
        fallback_used = gw.fallback_used
        budget_exhausted = gw.budget_exhausted
        issues.extend(gw.issues)
        warnings.extend(gw.warnings)
        if gw.succeeded and real_out.header is not None:
            header = real_out.header
            rows = real_out.rows
            for flag in real_out.prompt_injections:
                if flag not in doc_injections:
                    doc_injections.append(flag)
        else:
            incomplete = True
    elif not runtime_cfg.is_real and bool(simulate_fault):
        gw = run_bounded_fallback(
            core=core,
            tenant_id=tenant_id,
            document_id=document_id,
            job_id=job_id,
            run_id=run_id,
            allowed_evidence_ids={a.evidence_id for a in anchors},
            request_id=request_id,
            traceparent=traceparent,
            simulate_fault=simulate_fault,
        )
        model_version = gw.model_version
        repair_attempts = gw.repair_attempts
        fallback_used = gw.fallback_used
        budget_exhausted = gw.budget_exhausted
        issues.extend(gw.issues)
        warnings.extend(gw.warnings)
        if not gw.succeeded:
            incomplete = True

    _verify_evidence_coverage(header=header, rows=rows, anchors=anchors, issues=issues)

    if not rows:
        issues.append(
            ExtractionIssueData(
                code="NO_ROWS_EXTRACTED",
                severity="BLOCKING",
                scope="document",
                message="No structured product rows extracted; manual review required",
            )
        )

    has_blocking = any(i.severity == "BLOCKING" for i in issues)
    if incomplete or budget_exhausted:
        extraction_status = "EXTRACTION_INCOMPLETE"
    elif has_blocking or doc_injections:
        extraction_status = "NEEDS_REVIEW"
    else:
        extraction_status = "QUEUED_FOR_MATCH"

    if rows:
        avg_conf = sum(r.confidence_bps for r in rows) // len(rows)
    else:
        avg_conf = min(header.confidence_bps, 4000)

    return ExtractionOutput(
        document_id=document_id,
        run_id=run_id,
        document_type=header.document_type,
        extraction_method=method,
        extraction_status=extraction_status,
        confidence_bps=max(0, min(avg_conf, 10000)),
        header=header,
        pages=pages,
        rows=rows,
        evidence_anchors=anchors,
        warnings=list(dict.fromkeys(warnings)),
        prompt_injection_flags=list(dict.fromkeys(doc_injections)),
        issues=issues,
        parser_version=PARSER_VERSION,
        model_version=model_version,
        prompt_version=prompt_version,
        repair_attempts=repair_attempts,
        fallback_used=fallback_used,
        budget_exhausted=budget_exhausted,
        retryable=False,
        page_pngs=page_pngs,
    )
