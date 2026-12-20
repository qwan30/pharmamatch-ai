from __future__ import annotations

import hashlib
import io
import re
from typing import Any

from PIL import Image, ImageDraw
from pypdf import PdfReader, PdfWriter

from pharmamatch.contracts.document_ir import (
    EvidenceAnchorData,
    ExtractedHeaderData,
    ExtractedPageData,
    ExtractedRowData,
    ExtractionIssueData,
)
from pharmamatch.parsers.money_and_fields import (
    classify_document_type,
    detect_prompt_injections,
    extract_pharma_attributes,
    normalize_text,
)
from pharmamatch.parsers.spreadsheet import (
    TableHeader,
    classify_summary_row,
    parse_row_amounts,
    summary_issue,
    table_header,
)
from pharmamatch.providers.config import AIRuntimeConfig
from pharmamatch.providers.ocr_client import (
    OCRBridgeError,
    OCRPageResult,
    call_ocr_bridge,
)
from pharmamatch.stage_timings import measure

EXIF_ORIENTATION_TO_DEG = {
    1: 0,
    3: 180,
    6: 90,
    8: 270,
}

SUPPLIER_LINE_RE = re.compile(r"(?:supplier|nhà cung cấp|ncc)[:\s]+(.+)", re.IGNORECASE)
REF_LINE_RE = re.compile(
    r"(?:ref|reference|số|invoice no|quote no)[:\s#]+([A-Za-z0-9._/-]{3,40})",
    re.IGNORECASE,
)


def _render_preview_png(
    title: str, lines: list[str], width: int = 800, height: int = 1040
) -> bytes:
    img = Image.new("RGB", (width, height), color=(252, 250, 246))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, width - 20, height - 20], outline=(214, 211, 204), width=2)
    draw.text((40, 36), title[:90], fill=(24, 34, 48))
    y = 76
    for line in lines[:38]:
        safe = line.encode("ascii", errors="replace").decode("ascii")[:96]
        draw.text((40, y), safe, fill=(45, 55, 72))
        y += 22
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def _text_quality_bps(text: str) -> int:
    stripped = text.strip()
    if not stripped:
        return 0
    printable = sum(1 for ch in stripped if ch.isprintable() and ch != "\ufffd")
    ratio = printable / max(len(stripped), 1)
    if len(stripped) < 20:
        return min(int(ratio * 4000), 4000)
    return min(int(ratio * 9600), 10000)


def _parse_text_lines_to_rows(
    *,
    lines: list[str],
    page_no: int,
    source_type: str,
    provenance: str,
    artifact_sha256: str,
    start_ordinal: int,
    doc_type: str,
    layout: TableHeader | None = None,
) -> tuple[
    list[ExtractedRowData],
    list[EvidenceAnchorData],
    list[ExtractionIssueData],
    list[str],
    str | None,
    str | None,
    TableHeader | None,
]:
    rows: list[ExtractedRowData] = []
    anchors: list[EvidenceAnchorData] = []
    issues: list[ExtractionIssueData] = []
    injections: list[str] = []
    supplier_name: str | None = None
    ref_no: str | None = None
    ordinal = start_ordinal
    offset = 0

    for line_idx, raw_line in enumerate(lines):
        line = raw_line.strip()
        span_start = offset
        span_end = offset + len(raw_line)
        offset = span_end + 1
        if not line:
            continue

        line_inj = detect_prompt_injections(line)
        for flag in line_inj:
            if flag not in injections:
                injections.append(flag)

        delimiter = "|" if "|" in raw_line else "\t"
        parts = [part.strip() for part in raw_line.split(delimiter)]
        if mapping := table_header(parts):
            layout = mapping
            continue
        summary_kind = classify_summary_row(parts, layout)
        summary = summary_kind == "SUMMARY"
        if not summary and len(parts) < (2 if layout else 3):
            sup_m = SUPPLIER_LINE_RE.search(line)
            if sup_m and supplier_name is None:
                supplier_name = normalize_text(sup_m.group(1))
            ref_m = REF_LINE_RE.search(line)
            if ref_m and ref_no is None:
                ref_no = normalize_text(ref_m.group(1))
            continue

        ev_id = (
            f"ev-p{page_no}-summary{line_idx + 1}"
            if summary
            else f"ev-p{page_no}-r{ordinal + 1}"
        )
        anchors.append(
            EvidenceAnchorData(
                evidence_id=ev_id,
                artifact_id=None,
                source_type=source_type,
                page_no=page_no,
                bbox_milli=[],
                sheet_name=None,
                cell_ref=None,
                span_start=span_start,
                span_end=span_end,
                raw_text=line[:2000],
                artifact_sha256=artifact_sha256,
            )
        )

        if summary:
            issues.append(summary_issue(ev_id))
            continue
        ordinal += 1
        if layout:
            fields = {
                key: normalize_text(parts[idx])
                for key, idx in layout.columns.items()
                if idx < len(parts)
            }
            sku, name = fields.get("sku"), fields.get("name")
            pack, manufacturer = fields.get("pack"), fields.get("manufacturer")
        else:
            sku = normalize_text(parts[0]) if len(parts) >= 4 else None
            name = normalize_text(parts[1] if len(parts) >= 4 else parts[0])
            pack = normalize_text(parts[2]) if len(parts) >= 5 else None
            manufacturer = None
        width = len(parts)
        columns = layout or TableHeader({"qty": width - 2, "price": width - 1}, width)
        amounts = parse_row_amounts(columns, parts, ordinal, doc_type)
        issues.extend(amounts.issues)
        row_issues = list(dict.fromkeys(issue.code for issue in amounts.issues))
        if summary_kind == "AMBIGUOUS":
            issue = summary_issue(ev_id)
            issues.append(issue)
            row_issues.append(issue.code)
        if line_inj:
            row_issues.append("PROMPT_INJECTION_DETECTED")
            issues.append(
                ExtractionIssueData(
                    code="PROMPT_INJECTION_DETECTED",
                    severity="BLOCKING",
                    scope=f"row:{ordinal}",
                    message="Embedded prompt-injection text detected and neutralized as data",
                )
            )

        attrs = extract_pharma_attributes(f"{name or ''} {pack or ''}")
        rows.append(
            ExtractedRowData(
                source_row_key=f"P{page_no}!L{line_idx + 1}",
                ordinal=ordinal,
                raw_name=name,
                normalized_name=name.lower() if name else None,
                supplier_sku=sku,
                barcode=attrs.barcode,
                brand=None,
                ingredients_raw=attrs.ingredients_raw,
                strength_raw=list(attrs.strength_raw),
                dosage_form=attrs.dosage_form,
                route=None,
                release_type=None,
                manufacturer=manufacturer,
                pack_raw=pack or attrs.pack_raw,
                lot_number=attrs.lot_number,
                expiry_date=attrs.expiry_date,
                qty_packs=amounts.qty,
                order_unit="PACK" if amounts.qty is not None else None,
                unit_price_vnd=amounts.price,
                price_basis=amounts.price_basis,
                tax_bps=None,
                line_total_vnd=amounts.total,
                notes=None,
                provenance=provenance,
                confidence_bps=8800
                if (source_type == "PDF_TEXT" and not row_issues)
                else 6500,
                evidence_ids=[ev_id],
                warnings=[],
                issues=row_issues,
                prompt_injection_flags=line_inj,
            )
        )

    return rows, anchors, issues, injections, supplier_name, ref_no, layout


def _ocr_page_to_anchors(
    *,
    ocr_page: OCRPageResult,
    page_no: int,
    artifact_sha256: str,
) -> tuple[list[EvidenceAnchorData], list[str], str | None, str | None, str]:
    anchors: list[EvidenceAnchorData] = []
    injections: list[str] = []
    supplier_name: str | None = None
    ref_no: str | None = None
    text_lines: list[str] = []
    offset = 0
    for idx, line in enumerate(ocr_page.lines, start=1):
        text = line.text.strip()
        if not text:
            continue
        text_lines.append(text)
        span_start = offset
        span_end = offset + len(text)
        offset = span_end + 1
        for flag in detect_prompt_injections(text):
            if flag not in injections:
                injections.append(flag)
        if supplier_name is None and (sup_m := SUPPLIER_LINE_RE.search(text)):
            supplier_name = normalize_text(sup_m.group(1))
        if ref_no is None and (ref_m := REF_LINE_RE.search(text)):
            ref_no = normalize_text(ref_m.group(1))
        anchors.append(
            EvidenceAnchorData(
                evidence_id=f"ev-p{page_no}-l{idx}",
                artifact_id=None,
                source_type="OCR",
                page_no=page_no,
                bbox_milli=list(line.bbox_milli),
                sheet_name=None,
                cell_ref=None,
                span_start=span_start,
                span_end=span_end,
                raw_text=text[:2000],
                artifact_sha256=artifact_sha256,
            )
        )
    joined = "\n".join(text_lines)
    for flag in detect_prompt_injections(" ".join(text_lines)):
        if flag not in injections:
            injections.append(flag)
    return anchors, injections, supplier_name, ref_no, joined


def _native_lines_to_anchors(
    *,
    lines: list[str],
    page_no: int,
    artifact_sha256: str,
) -> list[EvidenceAnchorData]:
    anchors: list[EvidenceAnchorData] = []
    total = max(len(lines), 1)
    offset = 0
    ordinal = 0
    for idx, raw_line in enumerate(lines):
        text = raw_line.strip()
        span_start = offset
        span_end = offset + len(raw_line)
        offset = span_end + 1
        if not text:
            continue
        ordinal += 1
        y0 = min(int((idx / total) * 900) + 50, 950)
        y1 = min(y0 + max(int(900 / total), 25), 995)
        anchors.append(
            EvidenceAnchorData(
                evidence_id=f"ev-p{page_no}-l{ordinal}",
                artifact_id=None,
                source_type="PDF_TEXT",
                page_no=page_no,
                bbox_milli=[40, y0, 960, y1],
                sheet_name=None,
                cell_ref=None,
                span_start=span_start,
                span_end=span_end,
                raw_text=text[:2000],
                artifact_sha256=artifact_sha256,
            )
        )
    return anchors


def parse_pdf(
    *,
    data: bytes,
    artifact_sha256: str,
    filename: str,
    cfg: AIRuntimeConfig | None = None,
) -> tuple[
    str,
    ExtractedHeaderData,
    list[ExtractedPageData],
    list[ExtractedRowData],
    list[EvidenceAnchorData],
    list[ExtractionIssueData],
    list[str],
    list[str],
    dict[int, bytes],
]:
    reader = PdfReader(io.BytesIO(data))
    pages: list[ExtractedPageData] = []
    rows: list[ExtractedRowData] = []
    anchors: list[EvidenceAnchorData] = []
    issues: list[ExtractionIssueData] = []
    warnings: list[str] = []
    doc_injections: list[str] = []
    page_pngs: dict[int, bytes] = {}
    all_text_parts: list[str] = []
    supplier_name: str | None = None
    ref_no: str | None = None
    native_count = 0
    ocr_count = 0
    is_real = bool(cfg is not None and cfg.is_real)

    ocr_scan_pages: dict[int, OCRPageResult] = {}
    scan_page_indices: list[int] = []
    native_texts: dict[int, tuple[str, int]] = {}
    for page_no, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        quality = _text_quality_bps(raw_text)
        native_texts[page_no] = (raw_text, quality)
        if quality < 5000:
            scan_page_indices.append(page_no)

    native_type = classify_document_type(
        "\n".join(t for t, _ in native_texts.values()), filename
    )
    if is_real and scan_page_indices:
        assert cfg is not None
        writer = PdfWriter()
        for pno in scan_page_indices:
            writer.add_page(reader.pages[pno - 1])
        sub_buf = io.BytesIO()
        writer.write(sub_buf)
        try:
            with measure("OCR") as ocr:
                ocr_doc = call_ocr_bridge(
                    cfg=cfg,
                    data=sub_buf.getvalue(),
                    mime_type="application/pdf",
                    lang="vi",
                    max_pages=len(scan_page_indices),
                )
                for pno, ocr_page in zip(
                    scan_page_indices, ocr_doc.pages, strict=False
                ):
                    ocr_scan_pages[pno] = ocr_page
                ocr.degraded = len(ocr_scan_pages) != len(scan_page_indices) or any(
                    not page.lines for page in ocr_doc.pages
                )
        except OCRBridgeError as exc:
            warnings.append(exc.code)

    layout: TableHeader | None = None
    for page_no, page in enumerate(reader.pages, start=1):
        raw_text, quality = native_texts[page_no]
        box = page.mediabox
        width_px = max(round(float(box.width)), 1)
        height_px = max(round(float(box.height)), 1)
        rotation = int(page.get("/Rotate", 0) or 0) % 360
        if rotation not in (0, 90, 180, 270):
            rotation = 0

        if quality >= 5000:
            routing = "PDF_NATIVE"
            source_type = "PDF_TEXT"
            provenance = "DETERMINISTIC"
            native_count += 1
            lines = raw_text.splitlines()
            all_text_parts.append(raw_text)
            png_bytes = _render_preview_png(
                f"{filename} - Page {page_no} ({routing})",
                lines if lines else ["[Native PDF page]"],
            )
            page_pngs[page_no] = png_bytes
            pages.append(
                ExtractedPageData(
                    page_no=page_no,
                    routing=routing,
                    width_px=width_px,
                    height_px=height_px,
                    rotation_deg=rotation,
                    artifact_key=None,
                    checksum=hashlib.sha256(png_bytes).hexdigest(),
                    text_quality_bps=quality,
                    preview_path=None,
                )
            )
            p_rows, p_anchors, p_issues, p_inj, p_sup, p_ref, layout = (
                _parse_text_lines_to_rows(
                    lines=lines,
                    page_no=page_no,
                    source_type=source_type,
                    provenance=provenance,
                    artifact_sha256=artifact_sha256,
                    start_ordinal=len(rows),
                    doc_type=native_type,
                    layout=layout,
                )
            )
            rows.extend(p_rows)
            if p_anchors:
                anchors.extend(p_anchors)
            elif is_real and raw_text.strip():
                anchors.extend(
                    _native_lines_to_anchors(
                        lines=lines, page_no=page_no, artifact_sha256=artifact_sha256
                    )
                )
            issues.extend(p_issues)
            for flag in p_inj:
                if flag not in doc_injections:
                    doc_injections.append(flag)
            if supplier_name is None and p_sup is not None:
                supplier_name = p_sup
            if ref_no is None and p_ref is not None:
                ref_no = p_ref
        else:
            routing = "PDF_OCR"
            source_type = "OCR"
            provenance = "OCR"
            ocr_count += 1
            ocr_page = ocr_scan_pages.get(page_no)
            if is_real and ocr_page is not None and ocr_page.lines:
                png_bytes = ocr_page.rendered_png or _render_preview_png(
                    f"{filename} - Page {page_no} ({routing})",
                    [ln.text for ln in ocr_page.lines],
                )
                page_pngs[page_no] = png_bytes
                pages.append(
                    ExtractedPageData(
                        page_no=page_no,
                        routing=routing,
                        width_px=ocr_page.width_px,
                        height_px=ocr_page.height_px,
                        rotation_deg=ocr_page.rotation_deg,
                        artifact_key=None,
                        checksum=hashlib.sha256(png_bytes).hexdigest(),
                        text_quality_bps=ocr_page.text_quality_bps,
                        preview_path=None,
                    )
                )
                o_anchors, o_inj, o_sup, o_ref, joined_text = _ocr_page_to_anchors(
                    ocr_page=ocr_page,
                    page_no=page_no,
                    artifact_sha256=artifact_sha256,
                )
                anchors.extend(o_anchors)
                all_text_parts.append(joined_text)
                for flag in o_inj:
                    if flag not in doc_injections:
                        doc_injections.append(flag)
                if supplier_name is None and o_sup is not None:
                    supplier_name = o_sup
                if ref_no is None and o_ref is not None:
                    ref_no = o_ref
            else:
                if not raw_text.strip():
                    issues.append(
                        ExtractionIssueData(
                            code="OCR_LOW_QUALITY",
                            severity="BLOCKING",
                            scope=f"page:{page_no}",
                            message=f"Page {page_no} has no usable native text layer; routed to OCR review",
                        )
                    )
                lines = raw_text.splitlines()
                all_text_parts.append(raw_text)
                png_bytes = (
                    ocr_page.rendered_png
                    if ocr_page is not None and ocr_page.rendered_png
                    else _render_preview_png(
                        f"{filename} - Page {page_no} ({routing})",
                        lines if lines else ["[Scanned page - OCR review required]"],
                    )
                )
                page_pngs[page_no] = png_bytes
                pages.append(
                    ExtractedPageData(
                        page_no=page_no,
                        routing=routing,
                        width_px=width_px,
                        height_px=height_px,
                        rotation_deg=rotation,
                        artifact_key=None,
                        checksum=hashlib.sha256(png_bytes).hexdigest(),
                        text_quality_bps=quality,
                        preview_path=None,
                    )
                )
                p_rows, p_anchors, p_issues, p_inj, p_sup, p_ref, layout = (
                    _parse_text_lines_to_rows(
                        lines=lines,
                        page_no=page_no,
                        source_type=source_type,
                        provenance=provenance,
                        artifact_sha256=artifact_sha256,
                        start_ordinal=len(rows),
                        doc_type=native_type,
                        layout=layout,
                    )
                )
                rows.extend(p_rows)
                anchors.extend(p_anchors)
                issues.extend(p_issues)
                for flag in p_inj:
                    if flag not in doc_injections:
                        doc_injections.append(flag)
                if supplier_name is None and p_sup is not None:
                    supplier_name = p_sup
                if ref_no is None and p_ref is not None:
                    ref_no = p_ref

        if raw_text.strip() and not any(a.page_no == page_no for a in anchors):
            anchors.append(
                EvidenceAnchorData(
                    evidence_id=f"ev-p{page_no}-hdr",
                    artifact_id=None,
                    source_type=source_type,
                    page_no=page_no,
                    bbox_milli=[],
                    sheet_name=None,
                    cell_ref=None,
                    span_start=0,
                    span_end=min(len(raw_text), 500),
                    raw_text=raw_text[:2000],
                    artifact_sha256=artifact_sha256,
                )
            )

    if native_count > 0 and ocr_count > 0:
        method = "PDF_MIXED_ROUTED"
    elif ocr_count > 0:
        method = "PDF_OCR_PADDLE"
    else:
        method = "PDF_NATIVE_DOCLING"

    doc_type = classify_document_type("\n".join(all_text_parts), filename)
    header_evs = [anchors[0].evidence_id] if anchors else []
    header = ExtractedHeaderData(
        document_type=doc_type,
        supplier_name=supplier_name,
        reference_no=ref_no,
        issue_date=None,
        valid_until=None,
        currency="VND",
        net_total_vnd=None,
        tax_total_vnd=None,
        gross_total_vnd=None,
        evidence_ids=header_evs,
        provenance="DETERMINISTIC" if method == "PDF_NATIVE_DOCLING" else "OCR",
        confidence_bps=8800 if doc_type != "UNKNOWN" else 6500,
    )
    return (
        method,
        header,
        pages,
        rows,
        anchors,
        issues,
        warnings,
        doc_injections,
        page_pngs,
    )


def parse_image(
    *,
    data: bytes,
    artifact_sha256: str,
    filename: str,
    cfg: AIRuntimeConfig | None = None,
) -> tuple[
    ExtractedHeaderData,
    list[ExtractedPageData],
    list[ExtractedRowData],
    list[EvidenceAnchorData],
    list[ExtractionIssueData],
    list[str],
    list[str],
    dict[int, bytes],
]:
    with Image.open(io.BytesIO(data)) as img:
        orig_w, orig_h = img.size
        exif: Any = img.getexif()
        orientation = int(exif.get(274, 1)) if exif else 1
        rotation_deg = EXIF_ORIENTATION_TO_DEG.get(orientation, 0)
        ocr_hint = ""
        for meta_key in ("ocr_text", "Description", "Comment"):
            val = img.info.get(meta_key)
            if isinstance(val, str) and val.strip():
                ocr_hint = val.strip()
                break
        rgb = img.convert("RGB")
        if rotation_deg in (90, 180, 270):
            rgb = rgb.rotate(-rotation_deg, expand=True)
        out_buf = io.BytesIO()
        rgb.save(out_buf, format="PNG")
        preview_png = out_buf.getvalue()

    issues: list[ExtractionIssueData] = []
    warnings: list[str] = []
    rows: list[ExtractedRowData] = []
    anchors: list[EvidenceAnchorData] = []
    doc_injections: list[str] = []
    supplier_name: str | None = None
    ref_no: str | None = None
    joined_text = ocr_hint

    if cfg is not None and cfg.is_real:
        try:
            with measure("OCR") as ocr:
                ocr_doc = call_ocr_bridge(
                    cfg=cfg,
                    data=preview_png,
                    mime_type="image/png",
                    lang="vi",
                    max_pages=1,
                )
                ocr_page = ocr_doc.pages[0]
                quality = ocr_page.text_quality_bps
                anchors, doc_injections, supplier_name, ref_no, joined_text = (
                    _ocr_page_to_anchors(
                        ocr_page=ocr_page, page_no=1, artifact_sha256=artifact_sha256
                    )
                )
                ocr.degraded = not anchors
            if not anchors:
                issues.append(
                    ExtractionIssueData(
                        code="OCR_LOW_QUALITY",
                        severity="BLOCKING",
                        scope="page:1",
                        message="OCR bridge detected no readable text lines",
                    )
                )
        except OCRBridgeError as exc:
            quality = 1000
            warnings.append(exc.code)
            issues.append(
                ExtractionIssueData(
                    code="OCR_LOW_QUALITY",
                    severity="BLOCKING",
                    scope="page:1",
                    message=f"Host OCR bridge failed ({exc.code}); routed to manual review",
                )
            )
    else:
        quality = _text_quality_bps(ocr_hint) if ocr_hint else 2500
        if ocr_hint:
            rows, anchors, issues, doc_injections, supplier_name, ref_no, _ = (
                _parse_text_lines_to_rows(
                    lines=ocr_hint.splitlines(),
                    page_no=1,
                    source_type="OCR",
                    provenance="OCR",
                    artifact_sha256=artifact_sha256,
                    start_ordinal=0,
                    doc_type=classify_document_type(ocr_hint, filename),
                )
            )
        else:
            issues.append(
                ExtractionIssueData(
                    code="OCR_LOW_QUALITY",
                    severity="BLOCKING",
                    scope="page:1",
                    message="Image requires OCR verification in stub mode; no values fabricated",
                )
            )

    pages = [
        ExtractedPageData(
            page_no=1,
            routing="IMAGE_OCR",
            width_px=orig_w,
            height_px=orig_h,
            rotation_deg=rotation_deg,
            artifact_key=None,
            checksum=hashlib.sha256(preview_png).hexdigest(),
            text_quality_bps=quality,
            preview_path=None,
        )
    ]

    doc_type = classify_document_type(joined_text, filename)
    header = ExtractedHeaderData(
        document_type=doc_type,
        supplier_name=supplier_name,
        reference_no=ref_no,
        issue_date=None,
        valid_until=None,
        currency="VND",
        net_total_vnd=None,
        tax_total_vnd=None,
        gross_total_vnd=None,
        evidence_ids=[anchors[0].evidence_id] if anchors else [],
        provenance="OCR",
        confidence_bps=max(quality, 6800) if (rows or anchors) else 3500,
    )
    return (
        header,
        pages,
        rows,
        anchors,
        issues,
        warnings,
        doc_injections,
        {1: preview_png},
    )
