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


class JobDispatchInput(TypedDict):
    eventId: str
    jobId: str
    tenantId: str
    stage: str
    queue: str
    generation: int
    schemaVersion: int
    traceparent: str


class JobDispatchAck(TypedDict):
    accepted: bool
    taskId: str
    jobId: str
    queue: str


class ScanRequest(TypedDict):
    documentId: str
    jobId: str
    workerId: str
    fenceToken: int
    filename: str
    declaredMime: str
    maxBytes: int


class ScanReport(TypedDict):
    documentId: str
    verdict: str
    detectedMime: str
    serverSha256: str
    sizeBytes: int
    pageCount: int | None
    reasonCodes: list[str]
    scannerVersion: str
    retryable: bool


class Client:
    def __init__(self, base: str):
        self.base = base.rstrip("/")

    def ailive(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/health/live"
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

    def aiready(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/health/ready"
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

    def dispatchAiJob(
        self,
        body: JobDispatchInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/ai/v1/jobs/dispatch"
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

    def scanDocument(
        self,
        body: ScanRequest,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/ai/v1/scan"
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
