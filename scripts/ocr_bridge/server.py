from __future__ import annotations

import base64
import gc
import hmac
import io
import os
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
os.environ.setdefault("FLAGS_use_mkldnn", "0")

import fitz  # PyMuPDF
import numpy as np
from fastapi import FastAPI, Header, HTTPException
from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, Field

MAX_DECODED_BYTES = 25 * 1024 * 1024
MAX_OCR_SIDE_PX = max(640, int(os.getenv("OCR_BRIDGE_MAX_SIDE_PX", "1024")))


@asynccontextmanager
async def _lifespan(_app: FastAPI) -> AsyncIterator[None]:
    if os.getenv("OCR_BRIDGE_PREWARM", "1") != "0":
        _get_engine(os.getenv("OCR_BRIDGE_DEFAULT_LANG", "vi"))
    yield


app = FastAPI(
    title="PharmaMatch Host PaddleOCR Bridge",
    docs_url=None,
    redoc_url=None,
    lifespan=_lifespan,
)
_OCR_LOCK = threading.Lock()
_OCR_ENGINE: Any = None
_ENGINE_DESC = "uninitialized"


class OCRRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contentBase64: str = Field(min_length=1)
    mimeType: str = Field(min_length=3, max_length=120)
    lang: str = Field(default="vi", max_length=24)
    maxPages: int = Field(default=12, ge=1, le=30)


def _get_engine(lang: str) -> tuple[tuple[Any, Any], str]:
    global _OCR_ENGINE, _ENGINE_DESC
    with _OCR_LOCK:
        if _OCR_ENGINE is not None:
            return _OCR_ENGINE, _ENGINE_DESC
        from paddleocr import TextDetection, TextRecognition

        det_model = os.getenv("OCR_BRIDGE_DET_MODEL", "PP-OCRv5_server_det").strip()
        rec_model = os.getenv("OCR_BRIDGE_REC_MODEL", "").strip()
        threads = max(1, int(os.getenv("OCR_BRIDGE_CPU_THREADS", "4")))
        cached_rec = (
            Path.home() / ".paddlex" / "official_models" / "PP-OCRv5_server_rec"
        )
        latin_rec = (
            Path.home() / ".paddlex" / "official_models" / "latin_PP-OCRv5_mobile_rec"
        )
        use_cached_env = os.getenv("OCR_BRIDGE_USE_CACHED", "").strip()
        if not rec_model:
            if use_cached_env == "1" or (
                use_cached_env == "" and cached_rec.exists() and not latin_rec.exists()
            ):
                rec_model = "PP-OCRv5_server_rec"
            elif lang in {"vi", "en", "fr", "de"} and latin_rec.exists():
                rec_model = "latin_PP-OCRv5_mobile_rec"
            else:
                rec_model = "PP-OCRv5_server_rec"
        det_engine = TextDetection(
            model_name=det_model,
            enable_mkldnn=False,
            cpu_threads=threads,
        )
        rec_engine = TextRecognition(
            model_name=rec_model,
            enable_mkldnn=False,
            cpu_threads=threads,
        )
        _OCR_ENGINE = (det_engine, rec_engine)
        _ENGINE_DESC = f"paddleocr:{det_model}+{rec_model}"
        return _OCR_ENGINE, _ENGINE_DESC


def _check_auth(x_ocr_token: str | None) -> None:
    expected = os.getenv("OCR_BRIDGE_TOKEN", "").strip()
    if not expected:
        return
    if not x_ocr_token or not hmac.compare_digest(x_ocr_token, expected):
        raise HTTPException(status_code=401, detail="Unauthorized OCR bridge caller")


def _sort_lines(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Cluster vertically close detections (~15 milli units) so table rows read left-to-right.
    return sorted(
        items,
        key=lambda it: (
            round(((it["bboxMilli"][1] + it["bboxMilli"][3]) / 2) / 15),
            it["bboxMilli"][0],
        ),
    )


def _ocr_rgb_image(
    rgb: Image.Image, lang: str
) -> tuple[list[dict[str, Any]], int, str]:
    orig_w, orig_h = max(1, rgb.width), max(1, rgb.height)
    scale = min(1.0, MAX_OCR_SIDE_PX / max(orig_w, orig_h))
    work = rgb
    if scale < 1.0:
        work = rgb.resize(
            (max(1, round(orig_w * scale)), max(1, round(orig_h * scale))),
            Image.Resampling.BILINEAR,
        )
    work_w, work_h = max(1, work.width), max(1, work.height)
    bgr = np.asarray(work, dtype=np.uint8)[:, :, ::-1]
    (det_engine, rec_engine), desc = _get_engine(lang)
    with _OCR_LOCK:
        det_results = det_engine.predict(bgr)

    polys: list[Any] = []
    if det_results:
        raw_polys = det_results[0].get("dt_polys")
        if raw_polys is not None:
            polys = (
                raw_polys.tolist()
                if isinstance(raw_polys, np.ndarray)
                else list(raw_polys)
            )

    crops: list[np.ndarray] = []
    crop_boxes: list[list[int]] = []
    for poly in polys:
        pts = np.asarray(poly, dtype=np.float32)
        if pts.ndim != 2 or pts.shape[0] < 3:
            continue
        x0 = max(0, int(pts[:, 0].min()))
        y0 = max(0, int(pts[:, 1].min()))
        x1 = min(work_w, int(pts[:, 0].max()) + 1)
        y1 = min(work_h, int(pts[:, 1].max()) + 1)
        if x1 <= x0 + 1 or y1 <= y0 + 1:
            continue
        crops.append(bgr[y0:y1, x0:x1])
        crop_boxes.append(
            [
                max(0, min(1000, round((x0 / work_w) * 1000))),
                max(0, min(1000, round((y0 / work_h) * 1000))),
                max(0, min(1000, round((x1 / work_w) * 1000))),
                max(0, min(1000, round((y1 / work_h) * 1000))),
            ]
        )

    rec_results: list[Any] = []
    if crops:
        batch_size = min(16, max(1, int(os.getenv("OCR_BRIDGE_REC_BATCH_SIZE", "8"))))
        with _OCR_LOCK:
            rec_results = list(rec_engine.predict(crops, batch_size=batch_size))

    lines: list[dict[str, Any]] = []
    for idx, rec_item in enumerate(rec_results):
        if idx >= len(crop_boxes):
            break
        text = str(rec_item.get("rec_text") or "").strip()
        if not text:
            continue
        score = float(rec_item.get("rec_score") or 0.0)
        lines.append(
            {
                "text": text,
                "bboxMilli": crop_boxes[idx],
                "confidenceBps": max(0, min(10000, round(score * 10000))),
            }
        )
    sorted_lines = _sort_lines(lines)
    if sorted_lines:
        avg_conf = sum(it["confidenceBps"] for it in sorted_lines) // len(sorted_lines)
    else:
        avg_conf = 0
    gc.collect()
    return sorted_lines, avg_conf, desc


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "engine": _ENGINE_DESC}


@app.post("/ocr")
def run_ocr(
    req: OCRRequest,
    x_ocr_token: str | None = Header(default=None),
) -> dict[str, Any]:
    _check_auth(x_ocr_token)
    try:
        raw = base64.b64decode(req.contentBase64, validate=True)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid base64 payload") from None
    if not raw or len(raw) > MAX_DECODED_BYTES:
        raise HTTPException(status_code=400, detail="Payload empty or exceeds 25 MiB")

    mime = req.mimeType.split(";", 1)[0].strip().lower()
    pages_out: list[dict[str, Any]] = []
    engine_desc = _ENGINE_DESC

    if mime == "application/pdf" or raw.startswith(b"%PDF-"):
        try:
            doc = fitz.open(stream=raw, filetype="pdf")
        except (fitz.FileDataError, RuntimeError, ValueError) as exc:
            raise HTTPException(
                status_code=400, detail=f"Invalid PDF: {type(exc).__name__}"
            ) from None
        try:
            total = min(len(doc), req.maxPages)
            for idx in range(total):
                page = doc.load_page(idx)
                pix = page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0), alpha=False)
                png_bytes = pix.tobytes("png")
                rgb = Image.open(io.BytesIO(png_bytes)).convert("RGB")
                lines, quality, engine_desc = _ocr_rgb_image(rgb, req.lang)
                pages_out.append(
                    {
                        "pageNo": idx + 1,
                        "widthPx": rgb.width,
                        "heightPx": rgb.height,
                        "rotationDeg": int(page.rotation or 0) % 360,
                        "textQualityBps": quality,
                        "lines": lines,
                        "renderedPngBase64": base64.b64encode(png_bytes).decode(
                            "ascii"
                        ),
                    }
                )
        finally:
            doc.close()
    elif mime.startswith("image/") or raw.startswith(
        (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")
    ):
        try:
            with Image.open(io.BytesIO(raw)) as im:
                transposed = ImageOps.exif_transpose(im)
                rgb = transposed.convert("RGB")
        except (OSError, ValueError) as exc:
            raise HTTPException(
                status_code=400, detail=f"Invalid image: {type(exc).__name__}"
            ) from None
        lines, quality, engine_desc = _ocr_rgb_image(rgb, req.lang)
        pages_out.append(
            {
                "pageNo": 1,
                "widthPx": rgb.width,
                "heightPx": rgb.height,
                "rotationDeg": 0,
                "textQualityBps": quality,
                "lines": lines,
            }
        )
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported MIME type: {mime}")

    return {"engine": engine_desc, "pages": pages_out}


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("OCR_BRIDGE_HOST", "127.0.0.1")
    port = int(os.getenv("OCR_BRIDGE_PORT", "8899"))
    uvicorn.run(app, host=host, port=port, log_level="info")
