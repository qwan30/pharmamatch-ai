from __future__ import annotations

import base64
import hashlib
import hmac
import http.client
import io
import json
import os
import struct
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
import zlib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS_WP03 = ROOT / "artifacts/wp03"
ARTIFACTS_WP04 = ROOT / "artifacts/wp04"
ARTIFACTS_WP05 = ROOT / "artifacts/wp05"
ARTIFACTS_WP06 = ROOT / "artifacts/wp06"
ARTIFACTS_WP07 = ROOT / "artifacts/wp07"
ARTIFACTS_WP08 = ROOT / "artifacts/wp08"
ENV_FILE = ROOT / ".env.wp01"

CORE_ORIGIN = "http://127.0.0.1:8181"
AI_ORIGIN = "http://127.0.0.1:8182"
WEB_ORIGIN = "http://127.0.0.1:3180"

TENANT_A = "11111111-1111-4111-8111-111111111111"
TENANT_B = "22222222-2222-4222-8222-222222222222"

USERS = {
    "buyer": "10000000-0000-4000-8000-000000000001",
    "manager": "10000000-0000-4000-8000-000000000002",
    "admin": "10000000-0000-4000-8000-000000000003",
    "south": "10000000-0000-4000-8000-000000000004",
    "portal1": "10000000-0000-4000-8000-000000000006",
    "portal2": "10000000-0000-4000-8000-000000000007",
    "invite": "10000000-0000-4000-8000-000000000005",
}

WP03_RLS_TABLES = (
    "documents",
    "document_pages",
    "file_scan_results",
    "jobs",
    "job_attempts",
    "outbox_events",
)

WP04_RLS_TABLES = (
    "document_runs",
    "document_artifacts",
    "document_headers",
    "extracted_rows",
    "row_revisions",
    "ai_usage_events",
    "ai_daily_budgets",
)

WP05_RLS_TABLES = (
    "catalog_index_generations",
    "match_runs",
    "match_candidates",
    "match_decisions",
)

WP06_RLS_TABLES = (
    "review_tasks",
    "review_actions",
)

CLEAN_POST_SCAN_STATUSES = (
    "QUEUED",
    "PROCESSING",
    "NEEDS_REVIEW",
    "QUEUED_FOR_MATCH",
    "READY",
    "APPLIED",
)

MATCH_TERMINAL_STATUSES = ("NEEDS_REVIEW", "READY", "APPLIED", "FAILED")


def ensure_no_proxy() -> None:
    entries: list[str] = []
    for key in ("NO_PROXY", "no_proxy"):
        for item in os.environ.get(key, "").split(","):
            trimmed = item.strip()
            if trimmed and trimmed not in entries:
                entries.append(trimmed)
    for host in ("127.0.0.1", "localhost"):
        if host not in entries:
            entries.append(host)
    merged = ",".join(entries)
    os.environ["NO_PROXY"] = merged
    os.environ["no_proxy"] = merged


def load_env() -> dict[str, str]:
    ensure_no_proxy()
    if not ENV_FILE.is_file():
        raise RuntimeError(f"Missing local stack env file: {ENV_FILE}")
    values: dict[str, str] = {}
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip()
    os.environ.update(values)
    ensure_no_proxy()
    return values


def _no_proxy_opener() -> urllib.request.OpenerDirector:
    ensure_no_proxy()
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def oidc_token(username: str, env_vars: dict[str, str] | None = None) -> str:
    env = env_vars or load_env()
    issuer = env["PHARMAMATCH_OIDC_ISSUER"].rstrip("/")
    body = urllib.parse.urlencode(
        {
            "grant_type": "password",
            "client_id": "pm-integration",
            "username": username,
            "password": env["PM_USER_PASSWORD"],
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{issuer}/protocol/openid-connect/token",
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with _no_proxy_opener().open(req, timeout=15) as res:
        return str(json.loads(res.read().decode("utf-8"))["access_token"])


def workload_jwt(
    env_vars: dict[str, str],
    scope: str,
    *,
    aud: str = "pm-internal",
    sub: str | None = None,
    ttl: int = 45,
    **extra: Any,
) -> str:
    def _b64(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    now = int(time.time())
    subject = sub if sub is not None else ("dispatcher" if aud == "pm-ai" else "worker")
    payload: dict[str, Any] = {
        "iss": "pm-workload",
        "aud": aud,
        "sub": subject,
        "iat": now,
        "exp": now + ttl,
        "scope": scope,
        **extra,
    }
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    claims = _b64(json.dumps(payload).encode("utf-8"))
    signing_input = f"{header}.{claims}"
    sig = hmac.digest(
        env_vars["PM_WORKLOAD_KEY"].encode("utf-8"),
        signing_input.encode("utf-8"),
        hashlib.sha256,
    )
    return f"{signing_input}.{_b64(sig)}"


def make_traceparent(trace_id: str | None = None) -> tuple[str, str]:
    tid = trace_id or uuid.uuid4().hex
    span_id = uuid.uuid4().hex[:16]
    return tid, f"00-{tid}-{span_id}-01"


def api_request(
    method: str,
    path: str,
    *,
    base: str = CORE_ORIGIN,
    token: str | None = None,
    tenant: str | None = None,
    body: Any = None,
    version: int | None = None,
    idempotency_key: str | None | bool = None,
    expected_status: int | tuple[int, ...] | None = 200,
    trace_id: str | None = None,
    request_id: str | None = None,
    timeout: float = 20.0,
    last_event_id: str | None = None,
) -> tuple[int, dict[str, str], Any]:
    tid, tp = make_traceparent(trace_id)
    req_id = str(uuid.uuid4())
    headers: dict[str, str] = {
        "X-Request-Id": req_id,
        "traceparent": tp,
    }
    if last_event_id is not None:
        headers["Last-Event-ID"] = last_event_id
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if tenant:
        headers["X-Organization-Id"] = tenant
    if version is not None:
        headers["If-Match"] = f'"{version}"'

    raw_body: bytes | None = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        raw_body = json.dumps(body).encode("utf-8")
        if idempotency_key is not False:
            headers["Idempotency-Key"] = (
                idempotency_key if isinstance(idempotency_key, str) else str(uuid.uuid4())
            )
    elif method.upper() in {"POST", "PUT", "PATCH", "DELETE"} and isinstance(idempotency_key, str):
        headers["Idempotency-Key"] = idempotency_key

    url = path if path.startswith(("http://", "https://")) else base.rstrip("/") + path
    allowed = (
        None
        if expected_status is None
        else ((expected_status,) if isinstance(expected_status, int) else expected_status)
    )
    status = 0
    resp_headers: dict[str, str] = {}
    parsed: Any = None
    for attempt in range(7):
        req_id = request_id or str(uuid.uuid4())
        headers["X-Request-Id"] = req_id
        req = urllib.request.Request(url, method=method.upper(), headers=headers, data=raw_body)
        try:
            resp = _no_proxy_opener().open(req, timeout=timeout)
        except urllib.error.HTTPError as exc:
            resp = exc

        with resp:
            raw = resp.read()
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            status = resp.status
            if raw:
                try:
                    parsed = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    parsed = raw
            else:
                parsed = None

        if status == 429 and (allowed is None or 429 not in allowed) and attempt < 6:
            retry_after_raw = resp_headers.get("retry-after", "2")
            try:
                delay = max(1.0, min(float(retry_after_raw), 15.0))
            except ValueError:
                delay = 2.0
            time.sleep(delay)
            continue
        break

    if allowed is not None and status not in allowed:
        raise AssertionError(
            f"{method} {path}: expected status {allowed}, got {status}, body={parsed!r}"
        )

    if status < 400 and isinstance(parsed, dict) and "meta" in parsed:
        assert resp_headers.get("x-request-id"), f"Missing X-Request-Id on {method} {path}"
        assert "no-store" in resp_headers.get("cache-control", ""), (
            f"Missing Cache-Control: no-store on {method} {path}: {resp_headers.get('cache-control')!r}"
        )
        if resp_headers.get("traceparent"):
            assert resp_headers["traceparent"].split("-")[1] == tid
    elif status >= 400 and isinstance(parsed, dict) and "code" in parsed:
        assert "application/problem+json" in resp_headers.get("content-type", ""), (
            f"Expected problem+json on {method} {path}, got {resp_headers.get('content-type')!r}"
        )
        assert parsed.get("status") == status

    return status, resp_headers, parsed


def capability_put(
    upload: dict[str, Any],
    content: bytes,
    *,
    content_type: str | None = None,
    expected_status: int | tuple[int, ...] | None = 200,
) -> tuple[int, dict[str, str], Any]:
    path = upload["path"]
    url = path if path.startswith("http") else CORE_ORIGIN + path
    headers: dict[str, str] = {
        "X-Request-Id": str(uuid.uuid4()),
        "traceparent": make_traceparent()[1],
    }
    req_headers = upload.get("requiredHeaders") or {}
    for k, v in req_headers.items():
        headers[str(k)] = str(v)
    if content_type is not None:
        headers["Content-Type"] = content_type
    elif "Content-Type" not in headers and "content-type" not in {k.lower() for k in headers}:
        headers["Content-Type"] = "application/octet-stream"

    req = urllib.request.Request(url, method="PUT", headers=headers, data=content)
    try:
        resp = _no_proxy_opener().open(req, timeout=30)
    except urllib.error.HTTPError as exc:
        resp = exc
    with resp:
        raw = resp.read()
        resp_headers = {k.lower(): v for k, v in resp.headers.items()}
        status = resp.status
        try:
            parsed: Any = json.loads(raw.decode("utf-8")) if raw else None
        except (UnicodeDecodeError, json.JSONDecodeError):
            parsed = raw
    if expected_status is not None:
        allowed = (expected_status,) if isinstance(expected_status, int) else expected_status
        if status not in allowed:
            raise AssertionError(
                f"PUT {path}: expected {allowed}, got {status}, body={parsed!r}"
            )
    return status, resp_headers, parsed


def capability_get(
    download_path_or_info: str | dict[str, Any],
    *,
    expected_status: int | tuple[int, ...] | None = 200,
) -> tuple[int, dict[str, str], bytes]:
    path = (
        download_path_or_info["path"]
        if isinstance(download_path_or_info, dict)
        else download_path_or_info
    )
    url = path if path.startswith("http") else CORE_ORIGIN + path
    headers = {
        "X-Request-Id": str(uuid.uuid4()),
        "traceparent": make_traceparent()[1],
    }
    req = urllib.request.Request(url, method="GET", headers=headers)
    try:
        resp = _no_proxy_opener().open(req, timeout=30)
    except urllib.error.HTTPError as exc:
        resp = exc
    with resp:
        raw = resp.read()
        resp_headers = {k.lower(): v for k, v in resp.headers.items()}
        status = resp.status
    if expected_status is not None:
        allowed = (expected_status,) if isinstance(expected_status, int) else expected_status
        if status not in allowed:
            raise AssertionError(f"GET {path}: expected {allowed}, got {status}, body={raw[:300]!r}")
    return status, resp_headers, raw


def upload_and_finalize(
    token: str,
    tenant: str,
    *,
    filename: str,
    content_type: str,
    content: bytes,
    declared_type: str = "SUPPLIER_QUOTE",
    supplier_id: str | None = None,
    allow_duplicate: bool = False,
    expected_finalize_status: int | tuple[int, ...] = 202,
) -> tuple[dict[str, Any], dict[str, Any], tuple[int, dict[str, str], Any]]:
    digest = hashlib.sha256(content).hexdigest()
    init_body: dict[str, Any] = {
        "filename": filename,
        "contentType": content_type,
        "sizeBytes": len(content),
        "declaredType": declared_type,
        "clientSha256": digest,
    }
    if supplier_id is not None:
        init_body["supplierId"] = supplier_id
    _, _, init_res = api_request(
        "POST",
        "/api/v1/documents/upload-url",
        token=token,
        tenant=tenant,
        body=init_body,
        expected_status=201,
    )
    doc = init_res["data"]["document"]
    upload = init_res["data"]["upload"]
    _, _, receipt = capability_put(upload, content, expected_status=200)
    assert receipt["data"]["sha256"] == digest
    assert receipt["data"]["sizeBytes"] == len(content)

    fin = api_request(
        "POST",
        f"/api/v1/documents/{doc['id']}/finalize",
        token=token,
        tenant=tenant,
        version=doc["version"],
        body={"sha256": digest, "allowDuplicate": allow_duplicate},
        expected_status=expected_finalize_status,
    )
    return init_res["data"], receipt["data"], fin


def wait_for_document_status(
    token: str,
    tenant: str,
    document_id: str,
    target_statuses: tuple[str, ...] = ("QUEUED", "REJECTED", "FAILED", "CANCELLED"),
    *,
    timeout_s: float = 60.0,
    poll_s: float = 0.5,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_s
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        _, _, body = api_request(
            "GET",
            f"/api/v1/documents/{document_id}",
            token=token,
            tenant=tenant,
            expected_status=200,
        )
        last = body["data"]
        if last["document"]["status"] in target_statuses:
            return last
        time.sleep(poll_s)
    raise TimeoutError(
        f"Document {document_id} did not reach {target_statuses} within {timeout_s}s; last={last.get('document')}"
    )


def wait_for_job_state(
    token: str,
    tenant: str,
    job_id: str,
    target_states: tuple[str, ...] = ("SUCCEEDED", "DEAD_LETTER", "CANCELLED"),
    *,
    timeout_s: float = 90.0,
    poll_s: float = 0.5,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_s
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        _, _, body = api_request(
            "GET",
            f"/api/v1/jobs/{job_id}",
            token=token,
            tenant=tenant,
            expected_status=200,
        )
        last = body["data"]
        if last["job"]["state"] in target_states:
            return last
        time.sleep(poll_s)
    raise TimeoutError(
        f"Job {job_id} did not reach {target_states} within {timeout_s}s; last={last.get('job')}"
    )


def compose(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    ensure_no_proxy()
    project = os.environ.get("PM_COMPOSE_PROJECT", "pmwp01")
    return subprocess.run(
        ["docker", "compose", "-p", project, "--env-file", str(ENV_FILE), *args],
        cwd=ROOT,
        check=check,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def compose_services() -> list[str]:
    out = compose("config", "--services").stdout
    return [line.strip() for line in out.splitlines() if line.strip()]


def resolve_service_name(*candidates: str) -> str:
    services = compose_services()
    for name in candidates:
        if name in services:
            return name
    raise RuntimeError(f"None of {candidates} found in compose services: {services}")


def psql(sql: str) -> str:
    proc = compose(
        "exec",
        "-T",
        "postgres",
        "psql",
        "-U",
        "postgres",
        "-d",
        "pharmamatch",
        "-v",
        "ON_ERROR_STOP=1",
        "-Atc",
        sql,
    )
    return proc.stdout.strip()


def psql_json(sql: str) -> Any:
    raw = psql(sql)
    return json.loads(raw) if raw else None


def redis_broker(*args: str) -> str:
    proc = compose("exec", "-T", "broker", "redis-cli", *args)
    return proc.stdout.strip()


def open_sse_stream(
    token: str,
    tenant: str,
    *,
    last_event_id: str | None = None,
    timeout: float = 5.0,
) -> tuple[http.client.HTTPConnection, http.client.HTTPResponse]:
    conn = http.client.HTTPConnection("127.0.0.1", 8181, timeout=timeout)
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Organization-Id": tenant,
        "Accept": "text/event-stream",
        "X-Request-Id": str(uuid.uuid4()),
        "traceparent": make_traceparent()[1],
    }
    if last_event_id:
        headers["Last-Event-ID"] = last_event_id
    conn.request("GET", "/api/v1/events", headers=headers)
    resp = conn.getresponse()
    return conn, resp


def write_wp03_log(filename: str, lines: list[str]) -> Path:
    ARTIFACTS_WP03.mkdir(parents=True, exist_ok=True)
    path = ARTIFACTS_WP03 / filename
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_wp04_log(filename: str, lines: list[str]) -> Path:
    ARTIFACTS_WP04.mkdir(parents=True, exist_ok=True)
    path = ARTIFACTS_WP04 / filename
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_wp05_log(filename: str, lines: list[str]) -> Path:
    ARTIFACTS_WP05.mkdir(parents=True, exist_ok=True)
    path = ARTIFACTS_WP05 / filename
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_wp06_log(filename: str, lines: list[str]) -> Path:
    ARTIFACTS_WP06.mkdir(parents=True, exist_ok=True)
    path = ARTIFACTS_WP06 / filename
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_wp07_log(filename: str, lines: list[str]) -> Path:
    ARTIFACTS_WP07.mkdir(parents=True, exist_ok=True)
    path = ARTIFACTS_WP07 / filename
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_wp08_log(filename: str, lines: list[str]) -> Path:
    ARTIFACTS_WP08.mkdir(parents=True, exist_ok=True)
    path = ARTIFACTS_WP08 / filename
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def wait_for_review_tasks(
    token: str,
    tenant: str,
    document_id: str,
    *,
    min_count: int = 1,
    timeout_s: float = 90.0,
    poll_s: float = 0.6,
) -> list[dict[str, Any]]:
    deadline = time.monotonic() + timeout_s
    last: list[dict[str, Any]] = []
    while time.monotonic() < deadline:
        st, _, body = api_request(
            "GET",
            f"/api/v1/review/tasks?documentId={urllib.parse.quote(document_id, safe='')}&limit=100",
            token=token,
            tenant=tenant,
            expected_status=(200, 404),
        )
        if st == 200 and isinstance(body, dict):
            items = list(body.get("data") or [])
            last = items
            if len(items) >= min_count:
                return items
        time.sleep(poll_s)
    raise TimeoutError(
        f"Review tasks for document {document_id} (<{min_count}) not ready within {timeout_s}s; last={last!r}"
    )


def wait_for_document_matches(
    token: str,
    tenant: str,
    document_id: str,
    *,
    timeout_s: float = 90.0,
    poll_s: float = 0.6,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_s
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        st, _, body = api_request(
            "GET",
            f"/api/v1/documents/{document_id}/matches",
            token=token,
            tenant=tenant,
            expected_status=(200, 404),
        )
        if st == 200 and isinstance(body, dict):
            last = body["data"]
            if last.get("runId") and len(last.get("rows") or []) > 0:
                return last
        time.sleep(poll_s)
    raise TimeoutError(
        f"Matches for document {document_id} not ready within {timeout_s}s; last={last!r}"
    )


# ---------------------------------------------------------------------------
# Synthetic & Adversarial File Fixture Builders (100% synthetic, stdlib-only)
# ---------------------------------------------------------------------------


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def make_clean_png(tag: str = "clean", width: int = 16, height: int = 16) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw_rows = b"".join(b"\x00" + (b"\x1f\x6d\x4a" * width) for _ in range(height))
    idat = zlib.compress(raw_rows, level=6)
    text = f"SyntheticTag\x00{tag}".encode("ascii")
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"tEXt", text)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def make_pixel_bomb_png(width: int = 6000, height: int = 6000) -> bytes:
    """Valid PNG header declaring 36 MP (> 20 MP cap) with tiny zlib-compressed payload."""
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    compressor = zlib.compressobj(level=9)
    row = b"\x00" + (b"\x00" * width)
    chunks: list[bytes] = []
    for _ in range(height):
        part = compressor.compress(row)
        if part:
            chunks.append(part)
    chunks.append(compressor.flush())
    idat = b"".join(chunks)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def make_clean_pdf(tag: str = "synthetic-quote") -> bytes:
    safe_tag = "".join(ch for ch in tag if 32 <= ord(ch) < 127 and ch not in "()\\")
    stream = f"BT /F1 12 Tf 40 720 Td (PharmaMatch Synthetic {safe_tag}) Tj ET".encode("ascii")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"\nendstream\nendobj\n"
        ),
    ]
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = []
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(out)


def make_js_pdf(tag: str = "js-attack", tokens: str = "/OpenAction << /S /JavaScript /JS (app.alert(1)) >>") -> bytes:
    base = make_clean_pdf(tag)
    return base.replace(
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Catalog /Pages 2 0 R {tokens} >>".encode("ascii"),
    )


def make_encrypted_pdf(tag: str = "encrypted") -> bytes:
    base = make_clean_pdf(tag)
    return base.replace(
        b"<< /Size 6 /Root 1 0 R >>",
        b"<< /Size 6 /Root 1 0 R /Encrypt << /Filter /Standard /V 2 /R 3 >> >>",
    )


def make_malformed_pdf(tag: str = "corrupt") -> bytes:
    return f"%PDF-1.4\n1 0 obj\n<< /Broken ({tag})".encode("ascii")


def make_clean_csv(tag: str = "clean") -> bytes:
    return (
        "supplier_sku_code,description,qty_packs,unit_price_vnd\n"
        f"SUP-A-0101,PANA EXAMPLE EXTRA 500/65 H100 {tag},20,95000\n"
    ).encode()


def make_eicar_payload(tag: str = "") -> bytes:
    # Standard harmless EICAR antivirus test string constructed cleanly without raw literal trigger issues.
    part1 = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$"
    part2 = b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    suffix = f"\n# {tag}\n".encode("ascii") if tag else b"\n"
    return part1 + part2 + suffix


def _base_xlsx_entries(tag: str) -> dict[str, bytes]:
    return {
        "[Content_Types].xml": (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            b'<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            b'<Default Extension="xml" ContentType="application/xml"/>'
            b'<Override PartName="/xl/workbook.xml" '
            b'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            b'<Override PartName="/xl/worksheets/sheet1.xml" '
            b'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            b"</Types>"
        ),
        "_rels/.rels": (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            b'<Relationship Id="rId1" '
            b'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            b'Target="xl/workbook.xml"/>'
            b"</Relationships>"
        ),
        "xl/workbook.xml": (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            b'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            b'<sheets><sheet name="Quote" sheetId="1" r:id="rId1"/></sheets>'
            b"</workbook>"
        ),
        "xl/_rels/workbook.xml.rels": (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            b'<Relationship Id="rId1" '
            b'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            b'Target="worksheets/sheet1.xml"/>'
            b"</Relationships>"
        ),
        "xl/worksheets/sheet1.xml": (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            "<sheetData>"
            '<row r="1"><c r="A1" t="inlineStr"><is><t>PANA EXAMPLE EXTRA 500/65 H100 '
            f"{tag}</t></is></c></row>"
            "</sheetData></worksheet>"
        ).encode(),
    }


def _pack_zip(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for name, data in entries.items():
            info = zipfile.ZipInfo(filename=name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data)
    return buf.getvalue()


def make_clean_xlsx(tag: str = "clean") -> bytes:
    return _pack_zip(_base_xlsx_entries(tag))


def make_zip_bomb_xlsx(expanded_mib: int = 155) -> bytes:
    """Valid OOXML container whose inflated payload exceeds the 150 MiB limit."""
    entries = _base_xlsx_entries("zip-bomb")
    entries["xl/media/bomb.bin"] = b"0" * (expanded_mib * 1024 * 1024)
    return _pack_zip(entries)


def make_member_bomb_xlsx(member_count: int = 5050) -> bytes:
    """Valid OOXML container exceeding the 5,000 archive member cap."""
    entries = _base_xlsx_entries("member-bomb")
    for idx in range(member_count):
        entries[f"xl/junk/f{idx:05d}.txt"] = b"x"
    return _pack_zip(entries)


def make_macro_xlsx(tag: str = "macro") -> bytes:
    entries = _base_xlsx_entries(tag)
    entries["xl/vbaProject.bin"] = b"SYNTHETIC-VBA-MACRO-PAYLOAD"
    return _pack_zip(entries)


def make_external_link_xlsx(tag: str = "extlink") -> bytes:
    entries = _base_xlsx_entries(tag)
    entries["xl/_rels/workbook.xml.rels"] = (
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        b'<Relationship Id="rId1" '
        b'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        b'Target="worksheets/sheet1.xml"/>'
        b'<Relationship Id="rId2" '
        b'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/externalLink" '
        b'Target="http://169.254.169.254/latest/meta-data/" TargetMode="External"/>'
        b"</Relationships>"
    )
    return _pack_zip(entries)


def make_xml_bomb_xlsx(tag: str = "xmlbomb") -> bytes:
    entries = _base_xlsx_entries(tag)
    entries["xl/worksheets/sheet1.xml"] = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;&lol;">]>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData><row r=\"1\"><c r=\"A1\" t=\"inlineStr\"><is><t>&lol2;{tag}</t></is></c></row></sheetData>"
        "</worksheet>"
    ).encode()
    return _pack_zip(entries)


def make_spoofed_pe_bytes(tag: str = "spoof") -> bytes:
    return b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff" + tag.encode("ascii")


def make_html_polyglot_bytes(tag: str = "polyglot") -> bytes:
    return f"<!DOCTYPE html><html><body><script>alert('{tag}')</script></body></html>".encode()
