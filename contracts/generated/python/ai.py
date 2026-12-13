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


class EvidenceAnchor(TypedDict):
    evidenceId: str
    artifactId: str | None
    sourceType: str
    pageNo: int | None
    bboxMilli: list[int]
    sheetName: str | None
    cellRef: str | None
    spanStart: int | None
    spanEnd: int | None
    rawText: str
    artifactSha256: str


class ExtractionIssue(TypedDict):
    code: str
    severity: str
    scope: str
    message: str


class ExtractedHeader(TypedDict):
    documentType: str
    supplierName: str | None
    referenceNo: str | None
    issueDate: str | None
    validUntil: str | None
    currency: str | None
    netTotalVnd: str | None
    taxTotalVnd: str | None
    grossTotalVnd: str | None
    evidenceIds: list[str]
    provenance: str
    confidenceBps: int


class ExtractedPage(TypedDict):
    pageNo: int
    routing: str
    widthPx: int | None
    heightPx: int | None
    rotationDeg: int
    artifactKey: str | None
    checksum: str | None
    textQualityBps: int
    previewPath: str | None


class ExtractedRow(TypedDict):
    id: str | None
    revisionNo: int
    sourceRowKey: str
    ordinal: int
    rawName: str | None
    normalizedName: str | None
    supplierSku: str | None
    barcode: str | None
    brand: str | None
    ingredientsRaw: list[str]
    strengthRaw: list[str]
    dosageForm: str | None
    route: str | None
    releaseType: str | None
    manufacturer: str | None
    packRaw: str | None
    lotNumber: str | None
    expiryDate: str | None
    qtyPacks: int | None
    orderUnit: str | None
    unitPriceVnd: str | None
    priceBasis: str | None
    taxBps: int | None
    lineTotalVnd: str | None
    notes: str | None
    provenance: str
    confidenceBps: int
    evidenceIds: list[str]
    warnings: list[str]
    issues: list[str]
    promptInjectionFlags: list[str]


class AiUsageEvent(TypedDict):
    id: str
    documentId: str | None
    jobId: str | None
    runId: str | None
    callId: str
    attemptNo: int
    stage: str
    provider: str
    model: str
    promptVersion: str
    status: str
    inputTokens: int
    outputTokens: int
    cacheTokens: int
    latencyMs: int
    estimatedCostMicroUsd: int
    fallbackUsed: bool
    repairUsed: bool
    errorCode: str | None
    createdAt: str


class ExtractRequest(TypedDict):
    documentId: str
    jobId: str
    runId: str
    tenantId: str
    workerId: str
    fenceToken: int
    filename: str
    declaredMime: str
    simulateFault: NotRequired[str | None]


class ExtractReport(TypedDict):
    documentId: str
    runId: str
    documentType: str
    extractionMethod: str
    extractionStatus: str
    confidenceBps: int
    pageCount: int
    rowCount: int
    header: ExtractedHeader
    pages: list[ExtractedPage]
    rows: list[ExtractedRow]
    evidenceAnchors: list[EvidenceAnchor]
    warnings: list[str]
    promptInjectionFlags: list[str]
    issues: list[ExtractionIssue]
    parserVersion: str
    modelVersion: str
    promptVersion: str
    repairAttempts: int
    fallbackUsed: bool
    budgetExhausted: bool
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

    def extractDocument(
        self,
        body: ExtractRequest,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/ai/v1/extract"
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
