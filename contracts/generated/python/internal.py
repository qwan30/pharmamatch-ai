from __future__ import annotations
import json
from typing import TypedDict, NotRequired
from urllib.request import Request, urlopen
from urllib.parse import quote, urlencode


class Health(TypedDict):
    status: str


class Meta(TypedDict):
    request_id: str
    version: int
    has_more: NotRequired[bool]
    next_cursor: NotRequired[str | None]


class Problem(TypedDict):
    type: str
    title: str
    status: int
    code: str
    request_id: str
    current_version: NotRequired[int]


class JobClaimInput(TypedDict):
    workerId: str
    queue: str
    leaseSeconds: NotRequired[int]


class JobClaimResult(TypedDict):
    claimed: bool
    reason: str | None
    jobId: str
    tenantId: str | None
    entityType: str | None
    entityId: str | None
    runId: str | None
    stage: str | None
    queue: str | None
    generation: int
    fenceToken: int
    attemptNo: int
    leaseUntil: str | None
    inputHash: str | None
    traceparent: str | None
    payload: dict[str, object]


class JobHeartbeatInput(TypedDict):
    workerId: str
    fenceToken: int
    leaseSeconds: NotRequired[int]


class JobLease(TypedDict):
    jobId: str
    fenceToken: int
    leaseOwner: str
    leaseUntil: str
    state: str


class JobArtifactRef(TypedDict):
    kind: str
    objectKey: str
    sha256: str
    sizeBytes: int


class JobCompleteInput(TypedDict):
    workerId: str
    fenceToken: int
    inputHash: str
    outputSchemaVersion: int
    resultDigest: str
    artifacts: list[JobArtifactRef]
    result: dict[str, object]


class JobCompletion(TypedDict):
    jobId: str
    state: str
    fenceToken: int
    attemptNo: int
    completedAt: str


class JobFailInput(TypedDict):
    workerId: str
    fenceToken: int
    errorCode: str
    errorMessage: str
    retryable: bool
    retryAfterSeconds: NotRequired[int | None]


class JobFailureRecorded(TypedDict):
    jobId: str
    state: str
    fenceToken: int
    attemptNo: int
    dueAt: str | None


class DocumentScanResultInput(TypedDict):
    jobId: str
    workerId: str
    fenceToken: int
    inputHash: str
    verdict: str
    detectedMime: str
    serverSha256: str
    sizeBytes: int
    pageCount: int | None
    reasonCodes: list[str]
    scannerVersion: str
    retryable: bool


class DocumentScanRecorded(TypedDict):
    documentId: str
    documentStatus: str
    jobId: str
    jobState: str
    scanResultId: str
    verdict: str


class Client:
    def __init__(self, base: str):
        self.base = base.rstrip("/")

    def internalready(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/health/ready"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def claimJob(
        self,
        jobId: str,
        body: JobClaimInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/jobs/{jobId}/claim".replace(
            "{jobId}", quote(jobId, safe="")
        )
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def heartbeatJob(
        self,
        jobId: str,
        body: JobHeartbeatInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/jobs/{jobId}/heartbeat".replace(
            "{jobId}", quote(jobId, safe="")
        )
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def completeJob(
        self,
        jobId: str,
        body: JobCompleteInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/jobs/{jobId}/complete".replace(
            "{jobId}", quote(jobId, safe="")
        )
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def failJob(
        self,
        jobId: str,
        body: JobFailInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/jobs/{jobId}/fail".replace(
            "{jobId}", quote(jobId, safe="")
        )
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def recordDocumentScanResult(
        self,
        documentId: str,
        body: DocumentScanResultInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/documents/{documentId}/scan-result".replace(
            "{documentId}", quote(documentId, safe="")
        )
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def getDocumentQuarantineContent(
        self,
        documentId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/documents/{documentId}/quarantine-content".replace(
            "{documentId}", quote(documentId, safe="")
        )
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return response.read()
