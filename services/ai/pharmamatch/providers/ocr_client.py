from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Any, cast

import httpx

from pharmamatch.providers.config import AIRuntimeConfig


class OCRBridgeError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True, slots=True)
class OCRLineResult:
    text: str
    bbox_milli: list[int]
    confidence_bps: int


@dataclass(frozen=True, slots=True)
class OCRPageResult:
    page_no: int
    width_px: int
    height_px: int
    rotation_deg: int
    text_quality_bps: int
    lines: tuple[OCRLineResult, ...]
    rendered_png: bytes | None = None


@dataclass(frozen=True, slots=True)
class OCRDocumentResult:
    engine: str
    pages: tuple[OCRPageResult, ...]


def _clamp_milli(value: int) -> int:
    return max(0, min(1000, value))


def _parse_bbox(raw: object) -> list[int]:
    if not isinstance(raw, list):
        return [40, 40, 960, 120]
    raw_list = cast(list[Any], raw)
    if len(raw_list) != 4:
        return [40, 40, 960, 120]
    coords: list[int] = []
    for item in raw_list:
        if isinstance(item, (int, float)) and not isinstance(item, bool):
            coords.append(_clamp_milli(round(float(item))))
        else:
            return [40, 40, 960, 120]
    x0, y0, x1, y1 = coords
    return [min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)]


def call_ocr_bridge(
    *,
    cfg: AIRuntimeConfig,
    data: bytes,
    mime_type: str,
    lang: str = "vi",
    max_pages: int = 12,
) -> OCRDocumentResult:
    if not cfg.ocr_bridge_url:
        raise OCRBridgeError("OCR_BRIDGE_UNCONFIGURED", "OCR_BRIDGE_URL is missing")

    headers = {"Content-Type": "application/json"}
    if cfg.ocr_bridge_token:
        headers["X-OCR-Token"] = cfg.ocr_bridge_token

    payload = {
        "contentBase64": base64.b64encode(data).decode("ascii"),
        "mimeType": mime_type,
        "lang": lang,
        "maxPages": max_pages,
    }
    try:
        with httpx.Client(
            timeout=max(cfg.http_timeout_seconds, 180.0), trust_env=False
        ) as client:
            resp = client.post(
                f"{cfg.ocr_bridge_url}/ocr",
                headers=headers,
                json=payload,
            )
    except httpx.TimeoutException as exc:
        raise OCRBridgeError(
            "OCR_BRIDGE_TIMEOUT",
            f"OCR bridge timed out: {type(exc).__name__}",
        ) from None
    except httpx.HTTPError as exc:
        raise OCRBridgeError(
            "OCR_BRIDGE_UNAVAILABLE",
            f"OCR bridge request failed: {type(exc).__name__}",
        ) from None

    if not resp.is_success:
        raise OCRBridgeError(
            f"OCR_BRIDGE_HTTP_{resp.status_code}",
            f"OCR bridge returned HTTP {resp.status_code}",
        )

    try:
        raw_body = cast(dict[str, Any], resp.json())
    except ValueError:
        raise OCRBridgeError(
            "OCR_BRIDGE_INVALID_RESPONSE", "OCR bridge returned invalid JSON"
        ) from None

    raw_pages = raw_body.get("pages")
    if not isinstance(raw_pages, list) or not raw_pages:
        raise OCRBridgeError("OCR_BRIDGE_EMPTY", "OCR bridge returned no pages")

    pages: list[OCRPageResult] = []
    for idx, page_raw in enumerate(cast(list[Any], raw_pages), start=1):
        if not isinstance(page_raw, dict):
            continue
        p = cast(dict[str, Any], page_raw)
        lines: list[OCRLineResult] = []
        raw_lines = p.get("lines")
        if isinstance(raw_lines, list):
            for line_raw in cast(list[Any], raw_lines):
                if not isinstance(line_raw, dict):
                    continue
                ld = cast(dict[str, Any], line_raw)
                text = str(ld.get("text") or "").strip()
                if not text:
                    continue
                conf_raw = ld.get("confidenceBps")
                conf = (
                    max(0, min(10000, int(conf_raw)))
                    if isinstance(conf_raw, (int, float))
                    and not isinstance(conf_raw, bool)
                    else 0
                )
                lines.append(
                    OCRLineResult(
                        text=text,
                        bbox_milli=_parse_bbox(ld.get("bboxMilli")),
                        confidence_bps=conf,
                    )
                )
        png_b64 = p.get("renderedPngBase64")
        rendered_png: bytes | None = None
        if isinstance(png_b64, str) and png_b64:
            try:
                rendered_png = base64.b64decode(png_b64, validate=True)
            except ValueError:
                rendered_png = None
        pages.append(
            OCRPageResult(
                page_no=int(p.get("pageNo") or idx),
                width_px=max(1, int(p.get("widthPx") or 800)),
                height_px=max(1, int(p.get("heightPx") or 1040)),
                rotation_deg=int(p.get("rotationDeg") or 0) % 360,
                text_quality_bps=max(0, min(10000, int(p.get("textQualityBps") or 0))),
                lines=tuple(lines),
                rendered_png=rendered_png,
            )
        )
    if not pages:
        raise OCRBridgeError("OCR_BRIDGE_EMPTY", "OCR bridge parsed zero pages")
    return OCRDocumentResult(
        engine=str(raw_body.get("engine") or "paddleocr"),
        pages=tuple(pages),
    )
