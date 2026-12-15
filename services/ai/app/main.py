from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.routers.copilot import router as copilot_router
from app.routers.tasks import extract_correlation, problem_response
from app.routers.tasks import router as tasks_router
from pharmamatch.providers.config import AIRuntimeConfig

app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
app.include_router(tasks_router)
app.include_router(copilot_router)


@app.exception_handler(RequestValidationError)
def handle_validation_error(
    request: Request, _exc: RequestValidationError
) -> JSONResponse:
    request_id, _trace, headers = extract_correlation(request)
    return problem_response(
        status_code=422,
        code="VALIDATION_ERROR",
        title="Request validation failed",
        request_id=request_id,
        headers=headers,
    )


@app.exception_handler(StarletteHTTPException)
def handle_http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    request_id, _trace, headers = extract_correlation(request)
    code_map = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        409: "CONFLICT",
        422: "VALIDATION_ERROR",
        503: "UNAVAILABLE",
    }
    code = code_map.get(exc.status_code, f"HTTP_{exc.status_code}")
    title = str(exc.detail)[:160] if exc.detail else code.replace("_", " ").title()
    return problem_response(
        status_code=exc.status_code,
        code=code,
        title=title,
        request_id=request_id,
        headers=headers,
    )


@app.get("/health/live")
@app.get("/health/ready")
def health(request: Request) -> JSONResponse:
    request_id, _trace, headers = extract_correlation(request)
    if request.url.path.endswith("ready"):
        cfg = AIRuntimeConfig.from_env()
        missing = cfg.missing_requirements()
        if missing:
            return problem_response(
                status_code=503,
                code="UNAVAILABLE",
                title=f"Unavailable ({', '.join(missing[:4])})",
                request_id=request_id,
                headers=headers,
            )
    return JSONResponse(
        {"data": {"status": "ok"}, "meta": {"request_id": request_id, "version": 1}},
        headers=headers,
    )
