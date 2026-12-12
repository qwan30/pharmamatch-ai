import os
import re
import secrets
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)


@app.get("/health/live")
@app.get("/health/ready")
def health(request: Request) -> JSONResponse:
    request_id = request.headers.get("x-request-id", "")
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", request_id):
        request_id = str(uuid.uuid4())
    trace = request.headers.get("traceparent", "")
    parts = re.fullmatch(r"00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})", trace)
    tid = (
        parts[1]
        if parts and int(parts[1], 16) and int(parts[2], 16)
        else secrets.token_hex(16)
    )
    headers = {
        "X-Request-Id": request_id,
        "traceparent": f"00-{tid}-{secrets.token_hex(8)}-01",
        "Cache-Control": "no-store",
        "ETag": '"1"',
    }
    if request.url.path.endswith("ready") and (
        os.getenv("MODEL_MODE", "stub") != "stub"
        or os.getenv("CALIBRATED_AUTO_ENABLED", "false") != "false"
    ):
        return JSONResponse(
            {
                "type": "urn:pharmamatch:error:unavailable",
                "code": "UNAVAILABLE",
                "title": "Unavailable",
                "status": 503,
                "request_id": request_id,
            },
            503,
            headers,
            media_type="application/problem+json",
        )
    return JSONResponse(
        {"data": {"status": "ok"}, "meta": {"request_id": request_id, "version": 1}},
        headers=headers,
    )
