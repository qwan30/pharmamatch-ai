from __future__ import annotations

import hashlib
import os
import uuid
from dataclasses import dataclass
from typing import Any, Protocol, cast
from urllib.parse import quote

import httpx

from pharmamatch.security.workload_auth import mint_workload_token

DEFAULT_CORE_INTERNAL_URL = "http://keycloak:8181"
INTERNAL_AUDIENCE = "pm-internal"
STALE_CODES = frozenset({"STALE_FENCE", "STALE_RUN"})


class StaleFenceError(Exception):
    pass


class CoreInternalError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(f"{status_code} {code}: {message}")
        self.status_code = status_code
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ClaimedJob:
    claimed: bool
    reason: str | None
    job_id: str
    tenant_id: str | None
    entity_type: str | None
    entity_id: str | None
    run_id: str | None
    stage: str | None
    queue: str | None
    generation: int
    fence_token: int
    attempt_no: int
    lease_until: str | None
    input_hash: str | None
    traceparent: str | None
    payload: dict[str, Any]


@dataclass(frozen=True)
class QuarantinePayload:
    content: bytes
    sha256: str
    filename: str
    declared_mime: str
    exceeded_max_bytes: bool


@dataclass(frozen=True)
class BudgetReservation:
    allowed: bool
    reason: str | None
    day: str
    daily_token_cap: int
    reserved_tokens: int
    remaining_tokens: int
    reservation_id: str | None


class CoreInternalProtocol(Protocol):
    def claim_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        queue: str,
        lease_seconds: int,
        request_id: str,
        traceparent: str,
    ) -> ClaimedJob: ...

    def heartbeat_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        fence_token: int,
        lease_seconds: int,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]: ...

    def fetch_quarantine_content(
        self,
        *,
        document_id: str,
        job_id: str,
        fence_token: int,
        worker_id: str,
        max_bytes: int,
        request_id: str,
        traceparent: str,
    ) -> QuarantinePayload: ...

    def record_scan_result(
        self,
        *,
        document_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]: ...

    def fail_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        fence_token: int,
        error_code: str,
        error_message: str,
        retryable: bool,
        retry_after_seconds: int | None,
        observations: list[dict[str, object]] | None = None,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]: ...

    def upload_document_artifact(
        self,
        *,
        document_id: str,
        artifact_name: str,
        kind: str,
        content: bytes,
        job_id: str,
        fence_token: int,
        worker_id: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]: ...

    def reserve_ai_budget(
        self,
        *,
        tenant_id: str,
        job_id: str | None,
        call_id: str,
        provider: str,
        model: str,
        estimated_tokens: int,
        request_id: str,
        traceparent: str,
    ) -> BudgetReservation: ...

    def record_ai_usage(
        self,
        *,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]: ...

    def record_extraction_result(
        self,
        *,
        document_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]: ...

    def get_catalog_index_snapshot(
        self,
        *,
        tenant_id: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]: ...

    def record_match_result(
        self,
        *,
        document_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]: ...

    def promote_catalog_index_generation(
        self,
        *,
        generation_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]: ...


class MatchCoreProtocol(CoreInternalProtocol, Protocol):
    def resolve_match_candidates(
        self,
        *,
        job_id: str,
        worker_id: str,
        fence_token: int,
        request_id: str,
        traceparent: str,
        row_offset: int | None = None,
        sku_ids: list[str] | None = None,
    ) -> dict[str, Any]: ...


def _extract_problem(response: httpx.Response) -> tuple[str, str]:
    try:
        raw: object = response.json()
    except (ValueError, TypeError):
        raw = None
    if isinstance(raw, dict):
        body = cast(dict[str, Any], raw)
        code = str(body.get("code") or f"HTTP_{response.status_code}")
        title = str(body.get("title") or response.reason_phrase or "Error")
        return code, title
    return f"HTTP_{response.status_code}", response.reason_phrase or "Error"


def _raise_for_status(response: httpx.Response) -> None:
    if response.is_success:
        return
    code, title = _extract_problem(response)
    if response.status_code == 409 and code in STALE_CODES:
        raise StaleFenceError(f"{code}: {title}")
    raise CoreInternalError(response.status_code, code, title)


class CoreInternalClient:
    def __init__(
        self,
        *,
        base_url: str | None = None,
        workload_key: str | None = None,
        timeout_seconds: float = 15.0,
    ) -> None:
        self.base_url = (
            base_url or os.getenv("CORE_INTERNAL_URL") or DEFAULT_CORE_INTERNAL_URL
        ).rstrip("/")
        self.workload_key = (
            workload_key
            if workload_key is not None
            else os.getenv("PM_WORKLOAD_KEY", "")
        )
        self.timeout_seconds = timeout_seconds

    def _headers(
        self,
        *,
        scope: str,
        request_id: str,
        traceparent: str,
        idempotency_key: str | None = None,
    ) -> dict[str, str]:
        token = mint_workload_token(
            secret=self.workload_key,
            audience=INTERNAL_AUDIENCE,
            scope=scope,
            subject="ai",
        )
        headers: dict[str, str] = {
            "Authorization": f"Bearer {token}",
            "X-Request-Id": request_id,
            "traceparent": traceparent,
        }
        if idempotency_key is not None:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    def claim_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        queue: str,
        lease_seconds: int,
        request_id: str,
        traceparent: str,
    ) -> ClaimedJob:
        idem = f"claim:{job_id}:{uuid.uuid4().hex[:16]}"
        url = f"{self.base_url}/internal/v1/jobs/{quote(job_id, safe='')}/claim"
        with httpx.Client(timeout=self.timeout_seconds, trust_env=False) as client:
            resp = client.post(
                url,
                headers=self._headers(
                    scope="jobs.worker",
                    request_id=request_id,
                    traceparent=traceparent,
                    idempotency_key=idem,
                ),
                json={
                    "workerId": worker_id,
                    "queue": queue,
                    "leaseSeconds": lease_seconds,
                },
            )
            _raise_for_status(resp)
            data: dict[str, Any] = resp.json()["data"]
        return ClaimedJob(
            claimed=bool(data["claimed"]),
            reason=data.get("reason"),
            job_id=str(data["jobId"]),
            tenant_id=data.get("tenantId"),
            entity_type=data.get("entityType"),
            entity_id=data.get("entityId"),
            run_id=data.get("runId"),
            stage=data.get("stage"),
            queue=data.get("queue"),
            generation=int(data["generation"]),
            fence_token=int(data["fenceToken"]),
            attempt_no=int(data["attemptNo"]),
            lease_until=data.get("leaseUntil"),
            input_hash=data.get("inputHash"),
            traceparent=data.get("traceparent"),
            payload=dict(data.get("payload") or {}),
        )

    def heartbeat_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        fence_token: int,
        lease_seconds: int,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        idem = f"hb:{job_id}:{fence_token}:{uuid.uuid4().hex[:12]}"
        url = f"{self.base_url}/internal/v1/jobs/{quote(job_id, safe='')}/heartbeat"
        with httpx.Client(timeout=self.timeout_seconds, trust_env=False) as client:
            resp = client.post(
                url,
                headers=self._headers(
                    scope="jobs.worker",
                    request_id=request_id,
                    traceparent=traceparent,
                    idempotency_key=idem,
                ),
                json={
                    "workerId": worker_id,
                    "fenceToken": fence_token,
                    "leaseSeconds": lease_seconds,
                },
            )
            _raise_for_status(resp)
            result: dict[str, Any] = resp.json()["data"]
            return result

    def complete_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        fence_token: int,
        input_hash: str,
        output_schema_version: int,
        result_digest: str,
        artifacts: list[dict[str, Any]],
        result: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        url = f"{self.base_url}/internal/v1/jobs/{quote(job_id, safe='')}/complete"
        with httpx.Client(timeout=self.timeout_seconds, trust_env=False) as client:
            resp = client.post(
                url,
                headers=self._headers(
                    scope="jobs.worker",
                    request_id=request_id,
                    traceparent=traceparent,
                    idempotency_key=idempotency_key,
                ),
                json={
                    "workerId": worker_id,
                    "fenceToken": fence_token,
                    "inputHash": input_hash,
                    "outputSchemaVersion": output_schema_version,
                    "resultDigest": result_digest,
                    "artifacts": artifacts,
                    "result": result,
                },
            )
            _raise_for_status(resp)
            data: dict[str, Any] = resp.json()["data"]
            return data

    def fail_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        fence_token: int,
        error_code: str,
        error_message: str,
        retryable: bool,
        retry_after_seconds: int | None,
        observations: list[dict[str, object]] | None = None,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        idem = f"fail:{job_id}:{fence_token}"
        url = f"{self.base_url}/internal/v1/jobs/{quote(job_id, safe='')}/fail"
        body: dict[str, Any] = {
            "workerId": worker_id,
            "fenceToken": fence_token,
            "errorCode": error_code[:80],
            "errorMessage": error_message[:500] or "Worker failure",
            "retryable": retryable,
        }
        if observations is not None:
            body["observations"] = observations
        if retry_after_seconds is not None:
            body["retryAfterSeconds"] = retry_after_seconds
        with httpx.Client(timeout=self.timeout_seconds, trust_env=False) as client:
            resp = client.post(
                url,
                headers=self._headers(
                    scope="jobs.worker",
                    request_id=request_id,
                    traceparent=traceparent,
                    idempotency_key=idem,
                ),
                json=body,
            )
            _raise_for_status(resp)
            data: dict[str, Any] = resp.json()["data"]
            return data

    def record_scan_result(
        self,
        *,
        document_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        url = (
            f"{self.base_url}/internal/v1/documents/"
            f"{quote(document_id, safe='')}/scan-result"
        )
        with httpx.Client(timeout=self.timeout_seconds, trust_env=False) as client:
            resp = client.post(
                url,
                headers=self._headers(
                    scope="documents.scan",
                    request_id=request_id,
                    traceparent=traceparent,
                    idempotency_key=idempotency_key,
                ),
                json=payload,
            )
            _raise_for_status(resp)
            data: dict[str, Any] = resp.json()["data"]
            return data

    def fetch_quarantine_content(
        self,
        *,
        document_id: str,
        job_id: str,
        fence_token: int,
        worker_id: str,
        max_bytes: int,
        request_id: str,
        traceparent: str,
    ) -> QuarantinePayload:
        url = (
            f"{self.base_url}/internal/v1/documents/"
            f"{quote(document_id, safe='')}/quarantine-content"
        )
        params = {
            "jobId": job_id,
            "fenceToken": str(fence_token),
            "workerId": worker_id,
        }
        chunks: list[bytes] = []
        hasher = hashlib.sha256()
        total = 0
        exceeded = False
        with (
            httpx.Client(
                timeout=max(self.timeout_seconds, 30.0), trust_env=False
            ) as client,
            client.stream(
                "GET",
                url,
                params=params,
                headers=self._headers(
                    scope="documents.scan",
                    request_id=request_id,
                    traceparent=traceparent,
                ),
            ) as resp,
        ):
            if not resp.is_success:
                resp.read()
                _raise_for_status(resp)
            filename = resp.headers.get("x-document-filename", "")
            declared_mime = resp.headers.get("x-document-declared-mime", "")
            header_sha = resp.headers.get("x-document-sha256", "")
            for chunk in resp.iter_bytes(chunk_size=65536):
                if not chunk:
                    continue
                hasher.update(chunk)
                total += len(chunk)
                if total <= max_bytes:
                    chunks.append(chunk)
                else:
                    exceeded = True
                    break
        digest = (
            header_sha if (exceeded and len(header_sha) == 64) else hasher.hexdigest()
        )
        return QuarantinePayload(
            content=b"".join(chunks),
            sha256=digest,
            filename=filename,
            declared_mime=declared_mime,
            exceeded_max_bytes=exceeded,
        )

    def upload_document_artifact(
        self,
        *,
        document_id: str,
        artifact_name: str,
        kind: str,
        content: bytes,
        job_id: str,
        fence_token: int,
        worker_id: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        idem = f"art:{job_id}:{fence_token}:{artifact_name}"[:128]
        url = (
            f"{self.base_url}/internal/v1/documents/"
            f"{quote(document_id, safe='')}/artifacts/{quote(artifact_name, safe='')}"
        )
        headers = self._headers(
            scope="documents.extract",
            request_id=request_id,
            traceparent=traceparent,
            idempotency_key=idem,
        )
        headers["Content-Type"] = "application/octet-stream"
        with httpx.Client(
            timeout=max(self.timeout_seconds, 30.0), trust_env=False
        ) as client:
            resp = client.put(
                url,
                params={
                    "jobId": job_id,
                    "fenceToken": str(fence_token),
                    "workerId": worker_id,
                    "kind": kind,
                },
                headers=headers,
                content=content,
            )
            _raise_for_status(resp)
            data: dict[str, Any] = resp.json()["data"]
            return data

    def reserve_ai_budget(
        self,
        *,
        tenant_id: str,
        job_id: str | None,
        call_id: str,
        provider: str,
        model: str,
        estimated_tokens: int,
        request_id: str,
        traceparent: str,
    ) -> BudgetReservation:
        idem = f"budget:{call_id}"[:128]
        url = f"{self.base_url}/internal/v1/ai/budget/reserve"
        with httpx.Client(timeout=self.timeout_seconds, trust_env=False) as client:
            resp = client.post(
                url,
                headers=self._headers(
                    scope="ai.usage",
                    request_id=request_id,
                    traceparent=traceparent,
                    idempotency_key=idem,
                ),
                json={
                    "tenantId": tenant_id,
                    "jobId": job_id,
                    "callId": call_id,
                    "provider": provider,
                    "model": model,
                    "estimatedTokens": estimated_tokens,
                },
            )
            _raise_for_status(resp)
            data: dict[str, Any] = resp.json()["data"]
        return BudgetReservation(
            allowed=bool(data["allowed"]),
            reason=data.get("reason"),
            day=str(data["day"]),
            daily_token_cap=int(data["dailyTokenCap"]),
            reserved_tokens=int(data["reservedTokens"]),
            remaining_tokens=int(data["remainingTokens"]),
            reservation_id=data.get("reservationId"),
        )

    def record_ai_usage(
        self,
        *,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        url = f"{self.base_url}/internal/v1/ai/usage"
        with httpx.Client(timeout=self.timeout_seconds, trust_env=False) as client:
            resp = client.post(
                url,
                headers=self._headers(
                    scope="ai.usage",
                    request_id=request_id,
                    traceparent=traceparent,
                    idempotency_key=idempotency_key,
                ),
                json=payload,
            )
            _raise_for_status(resp)
            data: dict[str, Any] = resp.json()["data"]
            return data

    def record_extraction_result(
        self,
        *,
        document_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        url = (
            f"{self.base_url}/internal/v1/documents/"
            f"{quote(document_id, safe='')}/extraction-result"
        )
        with httpx.Client(
            timeout=max(self.timeout_seconds, 30.0), trust_env=False
        ) as client:
            resp = client.post(
                url,
                headers=self._headers(
                    scope="documents.extract",
                    request_id=request_id,
                    traceparent=traceparent,
                    idempotency_key=idempotency_key,
                ),
                json=payload,
            )
            _raise_for_status(resp)
            data: dict[str, Any] = resp.json()["data"]
            return data

    def resolve_match_candidates(
        self,
        *,
        job_id: str,
        worker_id: str,
        fence_token: int,
        request_id: str,
        traceparent: str,
        row_offset: int | None = None,
        sku_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        if (row_offset is None) == (not sku_ids):
            raise ValueError("Specify a row offset or SKU ids")
        payload: dict[str, Any] = {"workerId": worker_id, "fenceToken": fence_token}
        if row_offset is not None:
            payload["rowOffset"] = row_offset
            key_scope = f"offset:{row_offset}"
        else:
            payload["skuIds"] = sku_ids
            sku_digest = hashlib.sha256(
                ",".join(sku_ids or []).encode("utf-8")
            ).hexdigest()[:16]
            key_scope = f"skus:{sku_digest}"
        url = f"{self.base_url}/internal/v1/jobs/{quote(job_id, safe='')}/match-candidates"
        with httpx.Client(
            timeout=max(self.timeout_seconds, 12.0), trust_env=False
        ) as client:
            resp = client.post(
                url,
                headers=self._headers(
                    scope="documents.match",
                    request_id=request_id,
                    traceparent=traceparent,
                    idempotency_key=f"candidates:{job_id}:{fence_token}:{key_scope}",
                ),
                json=payload,
            )
            _raise_for_status(resp)
            return cast(dict[str, Any], resp.json()["data"])

    def get_catalog_index_snapshot(
        self,
        *,
        tenant_id: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        url = f"{self.base_url}/internal/v1/catalog/index-snapshot"
        items: list[dict[str, Any]] = []
        digest = hashlib.sha256()
        active = 0
        cursor = ""
        first: dict[str, Any] | None = None
        inconsistent = CoreInternalError(
            409, "CATALOG_CHANGED", "Inconsistent catalog snapshot"
        )
        with httpx.Client(
            timeout=max(self.timeout_seconds, 30.0), trust_env=False
        ) as client:
            while True:
                params = {"tenantId": tenant_id, "limit": "200"}
                if cursor:
                    params["cursor"] = cursor
                resp = client.get(
                    url,
                    params=params,
                    headers=self._headers(
                        scope="catalog.index",
                        request_id=request_id,
                        traceparent=traceparent,
                    ),
                )
                _raise_for_status(resp)
                data: dict[str, Any] = resp.json()["data"]
                if first is None:
                    first = data
                if data["tenantId"] != tenant_id or any(
                    data[key] != first[key]
                    for key in ("activeSkuCount", "archivedSkuCount", "checksum")
                ):
                    raise inconsistent
                total = data["activeSkuCount"] + data["archivedSkuCount"]
                page = data["items"]
                if len(page) != min(200, total - len(items)):
                    raise inconsistent
                for row in page:
                    if row["skuId"] <= cursor or row["status"] not in (
                        "ACTIVE",
                        "ARCHIVED",
                    ):
                        raise inconsistent
                    cursor = row["skuId"]
                    if row["status"] == "ACTIVE":
                        active += 1
                        digest.update(
                            f"{cursor}:{row['skuRevisionId']}:{row['identitySignature']}\n".encode()
                        )
                items.extend(page)
                if len(items) == total:
                    if (
                        active != first["activeSkuCount"]
                        or digest.hexdigest() != first["checksum"]
                    ):
                        raise inconsistent
                    return {**first, "items": items}

    def record_match_result(
        self,
        *,
        document_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        url = (
            f"{self.base_url}/internal/v1/documents/"
            f"{quote(document_id, safe='')}/match-result"
        )
        with httpx.Client(
            timeout=max(self.timeout_seconds, 30.0), trust_env=False
        ) as client:
            resp = client.post(
                url,
                headers=self._headers(
                    scope="documents.match",
                    request_id=request_id,
                    traceparent=traceparent,
                    idempotency_key=idempotency_key,
                ),
                json=payload,
            )
            _raise_for_status(resp)
            data: dict[str, Any] = resp.json()["data"]
            return data

    def promote_catalog_index_generation(
        self,
        *,
        generation_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
        request_id: str,
        traceparent: str,
    ) -> dict[str, Any]:
        url = (
            f"{self.base_url}/internal/v1/catalog/index/generations/"
            f"{quote(generation_id, safe='')}/promote"
        )
        with httpx.Client(
            timeout=max(self.timeout_seconds, 20.0), trust_env=False
        ) as client:
            resp = client.post(
                url,
                headers=self._headers(
                    scope="catalog.index",
                    request_id=request_id,
                    traceparent=traceparent,
                    idempotency_key=idempotency_key,
                ),
                json=payload,
            )
            _raise_for_status(resp)
            data: dict[str, Any] = resp.json()["data"]
            return data
