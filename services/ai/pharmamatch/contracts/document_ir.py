from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

PARSER_VERSION = "pm-parser-1.0.0"
DEFAULT_STUB_MODEL_VERSION = "stub-doc-extractor-v1"
DEFAULT_PROMPT_VERSION = "extract-v1.0"


@dataclass(frozen=True)
class EvidenceAnchorData:
    evidence_id: str
    artifact_id: str | None
    source_type: str
    page_no: int | None
    bbox_milli: list[int]
    sheet_name: str | None
    cell_ref: str | None
    span_start: int | None
    span_end: int | None
    raw_text: str
    artifact_sha256: str

    def to_api_dict(self) -> dict[str, Any]:
        return {
            "evidenceId": self.evidence_id,
            "artifactId": self.artifact_id,
            "sourceType": self.source_type,
            "pageNo": self.page_no,
            "bboxMilli": list(self.bbox_milli),
            "sheetName": self.sheet_name,
            "cellRef": self.cell_ref,
            "spanStart": self.span_start,
            "spanEnd": self.span_end,
            "rawText": self.raw_text[:2000],
            "artifactSha256": self.artifact_sha256,
        }

    def to_ir_dict(self) -> dict[str, Any]:
        bbox: list[float] | None = None
        if len(self.bbox_milli) == 4:
            bbox = [round(v / 1000.0, 4) for v in self.bbox_milli]
        text_span: dict[str, int] | None = None
        if self.span_start is not None and self.span_end is not None:
            text_span = {"start": self.span_start, "end": self.span_end}
        return {
            "evidenceId": self.evidence_id,
            "artifactId": self.artifact_id,
            "sourceType": self.source_type,
            "pageNo": self.page_no,
            "bbox": bbox,
            "sheetName": self.sheet_name,
            "cellRef": self.cell_ref,
            "textSpan": text_span,
            "rawText": self.raw_text[:2000],
            "artifactSha256": self.artifact_sha256,
        }


@dataclass(frozen=True)
class ExtractionIssueData:
    code: str
    severity: str
    scope: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code[:80],
            "severity": self.severity,
            "scope": self.scope[:120],
            "message": self.message[:400],
        }


def _empty_str_list() -> list[str]:
    return []


def _empty_png_map() -> dict[int, bytes]:
    return {}


@dataclass
class ExtractedHeaderData:
    document_type: str = "UNKNOWN"
    supplier_name: str | None = None
    reference_no: str | None = None
    issue_date: str | None = None
    valid_until: str | None = None
    currency: str | None = "VND"
    net_total_vnd: str | None = None
    tax_total_vnd: str | None = None
    gross_total_vnd: str | None = None
    evidence_ids: list[str] = field(default_factory=_empty_str_list)
    provenance: str = "DETERMINISTIC"
    confidence_bps: int = 8500

    def to_api_dict(self) -> dict[str, Any]:
        return {
            "documentType": self.document_type,
            "supplierName": self.supplier_name,
            "referenceNo": self.reference_no,
            "issueDate": self.issue_date,
            "validUntil": self.valid_until,
            "currency": self.currency,
            "netTotalVnd": self.net_total_vnd,
            "taxTotalVnd": self.tax_total_vnd,
            "grossTotalVnd": self.gross_total_vnd,
            "evidenceIds": list(self.evidence_ids),
            "provenance": self.provenance,
            "confidenceBps": self.confidence_bps,
        }

    def to_ir_dict(self) -> dict[str, Any]:
        return {
            "supplierName": self.supplier_name,
            "referenceNo": self.reference_no,
            "issueDate": self.issue_date,
            "validUntil": self.valid_until,
            "currency": self.currency,
            "netTotalVnd": self.net_total_vnd,
            "taxTotalVnd": self.tax_total_vnd,
            "grossTotalVnd": self.gross_total_vnd,
            "evidenceIds": list(self.evidence_ids),
            "provenance": self.provenance,
        }


@dataclass
class ExtractedPageData:
    page_no: int
    routing: str
    width_px: int | None
    height_px: int | None
    rotation_deg: int
    artifact_key: str | None
    checksum: str | None
    text_quality_bps: int
    preview_path: str | None = None

    def to_api_dict(self) -> dict[str, Any]:
        return {
            "pageNo": self.page_no,
            "routing": self.routing,
            "widthPx": self.width_px,
            "heightPx": self.height_px,
            "rotationDeg": self.rotation_deg,
            "artifactKey": self.artifact_key,
            "checksum": self.checksum,
            "textQualityBps": self.text_quality_bps,
            "previewPath": self.preview_path,
        }

    def to_ir_dict(self) -> dict[str, Any]:
        return {
            "pageNo": self.page_no,
            "routing": self.routing,
            "widthPx": self.width_px,
            "heightPx": self.height_px,
            "rotationDeg": self.rotation_deg,
            "artifactKey": self.artifact_key,
            "checksum": self.checksum,
            "textQuality": round(self.text_quality_bps / 10000.0, 4),
        }


@dataclass
class ExtractedRowData:
    source_row_key: str
    ordinal: int
    raw_name: str | None = None
    normalized_name: str | None = None
    supplier_sku: str | None = None
    barcode: str | None = None
    brand: str | None = None
    ingredients_raw: list[str] = field(default_factory=_empty_str_list)
    strength_raw: list[str] = field(default_factory=_empty_str_list)
    dosage_form: str | None = None
    route: str | None = None
    release_type: str | None = None
    manufacturer: str | None = None
    pack_raw: str | None = None
    lot_number: str | None = None
    expiry_date: str | None = None
    qty_packs: int | None = None
    order_unit: str | None = None
    unit_price_vnd: str | None = None
    price_basis: str | None = None
    tax_bps: int | None = None
    line_total_vnd: str | None = None
    notes: str | None = None
    provenance: str = "DETERMINISTIC"
    confidence_bps: int = 8500
    evidence_ids: list[str] = field(default_factory=_empty_str_list)
    warnings: list[str] = field(default_factory=_empty_str_list)
    issues: list[str] = field(default_factory=_empty_str_list)
    prompt_injection_flags: list[str] = field(default_factory=_empty_str_list)
    row_id: str | None = None
    revision_no: int = 1

    def to_api_dict(self) -> dict[str, Any]:
        return {
            "id": self.row_id,
            "revisionNo": self.revision_no,
            "sourceRowKey": self.source_row_key,
            "ordinal": self.ordinal,
            "rawName": self.raw_name,
            "normalizedName": self.normalized_name,
            "supplierSku": self.supplier_sku,
            "barcode": self.barcode,
            "brand": self.brand,
            "ingredientsRaw": list(self.ingredients_raw),
            "strengthRaw": list(self.strength_raw),
            "dosageForm": self.dosage_form,
            "route": self.route,
            "releaseType": self.release_type,
            "manufacturer": self.manufacturer,
            "packRaw": self.pack_raw,
            "lotNumber": self.lot_number,
            "expiryDate": self.expiry_date,
            "qtyPacks": self.qty_packs,
            "orderUnit": self.order_unit,
            "unitPriceVnd": self.unit_price_vnd,
            "priceBasis": self.price_basis,
            "taxBps": self.tax_bps,
            "lineTotalVnd": self.line_total_vnd,
            "notes": self.notes,
            "provenance": self.provenance,
            "confidenceBps": self.confidence_bps,
            "evidenceIds": list(self.evidence_ids),
            "warnings": list(self.warnings),
            "issues": list(self.issues),
            "promptInjectionFlags": list(self.prompt_injection_flags),
        }

    def to_ir_dict(self) -> dict[str, Any]:
        return {
            "sourceRowKey": self.source_row_key,
            "ordinal": self.ordinal,
            "rawName": self.raw_name,
            "normalizedName": self.normalized_name,
            "supplierSku": self.supplier_sku,
            "barcode": self.barcode,
            "brand": self.brand,
            "ingredientsRaw": list(self.ingredients_raw),
            "strengthRaw": list(self.strength_raw),
            "dosageForm": self.dosage_form,
            "route": self.route,
            "releaseType": self.release_type,
            "manufacturer": self.manufacturer,
            "packRaw": self.pack_raw,
            "lotNumber": self.lot_number,
            "expiryDate": self.expiry_date,
            "qtyPacks": self.qty_packs,
            "orderUnit": self.order_unit,
            "unitPriceVnd": self.unit_price_vnd,
            "priceBasis": self.price_basis,
            "taxBps": self.tax_bps,
            "lineTotalVnd": self.line_total_vnd,
            "notes": self.notes,
            "provenance": self.provenance,
            "confidence": round(self.confidence_bps / 10000.0, 4),
            "evidenceIds": list(self.evidence_ids),
            "warnings": list(self.warnings),
            "issues": list(self.issues),
            "promptInjectionFlags": list(self.prompt_injection_flags),
        }


@dataclass
class ExtractionOutput:
    document_id: str
    run_id: str
    document_type: str
    extraction_method: str
    extraction_status: str
    confidence_bps: int
    header: ExtractedHeaderData
    pages: list[ExtractedPageData]
    rows: list[ExtractedRowData]
    evidence_anchors: list[EvidenceAnchorData]
    warnings: list[str]
    prompt_injection_flags: list[str]
    issues: list[ExtractionIssueData]
    parser_version: str = PARSER_VERSION
    model_version: str = DEFAULT_STUB_MODEL_VERSION
    prompt_version: str = DEFAULT_PROMPT_VERSION
    repair_attempts: int = 0
    fallback_used: bool = False
    budget_exhausted: bool = False
    retryable: bool = False
    page_pngs: dict[int, bytes] = field(default_factory=_empty_png_map)

    def to_ir_json(self) -> dict[str, Any]:
        return {
            "schemaVersion": "1.0",
            "documentId": self.document_id,
            "runId": self.run_id,
            "documentType": self.document_type,
            "extractionMethod": self.extraction_method,
            "extractionStatus": self.extraction_status,
            "confidence": round(self.confidence_bps / 10000.0, 4),
            "parserVersion": self.parser_version,
            "modelVersion": self.model_version,
            "promptVersion": self.prompt_version,
            "headers": self.header.to_ir_dict(),
            "pages": [p.to_ir_dict() for p in self.pages],
            "rows": [r.to_ir_dict() for r in self.rows],
            "evidenceAnchors": [e.to_ir_dict() for e in self.evidence_anchors],
            "warnings": list(self.warnings),
            "promptInjectionFlags": list(self.prompt_injection_flags),
            "issues": [i.to_dict() for i in self.issues],
        }

    def to_extract_report_dict(self) -> dict[str, Any]:
        return {
            "documentId": self.document_id,
            "runId": self.run_id,
            "documentType": self.document_type,
            "extractionMethod": self.extraction_method,
            "extractionStatus": self.extraction_status,
            "confidenceBps": self.confidence_bps,
            "pageCount": len(self.pages),
            "rowCount": len(self.rows),
            "header": self.header.to_api_dict(),
            "pages": [p.to_api_dict() for p in self.pages],
            "rows": [r.to_api_dict() for r in self.rows],
            "evidenceAnchors": [e.to_api_dict() for e in self.evidence_anchors],
            "warnings": list(self.warnings),
            "promptInjectionFlags": list(self.prompt_injection_flags),
            "issues": [i.to_dict() for i in self.issues],
            "parserVersion": self.parser_version,
            "modelVersion": self.model_version,
            "promptVersion": self.prompt_version,
            "repairAttempts": self.repair_attempts,
            "fallbackUsed": self.fallback_used,
            "budgetExhausted": self.budget_exhausted,
            "retryable": self.retryable,
        }

    def to_internal_result_payload(
        self,
        *,
        job_id: str,
        worker_id: str,
        fence_token: int,
        input_hash: str,
    ) -> dict[str, Any]:
        return {
            "jobId": job_id,
            "runId": self.run_id,
            "workerId": worker_id,
            "fenceToken": fence_token,
            "inputHash": input_hash,
            "extractionMethod": self.extraction_method,
            "extractionStatus": self.extraction_status,
            "confidenceBps": self.confidence_bps,
            "parserVersion": self.parser_version,
            "modelVersion": self.model_version,
            "promptVersion": self.prompt_version,
            "header": self.header.to_api_dict(),
            "pages": [p.to_api_dict() for p in self.pages],
            "rows": [r.to_api_dict() for r in self.rows],
            "evidenceAnchors": [e.to_api_dict() for e in self.evidence_anchors],
            "warnings": list(self.warnings),
            "promptInjectionFlags": list(self.prompt_injection_flags),
            "issues": [i.to_dict() for i in self.issues],
            "retryable": self.retryable,
        }
