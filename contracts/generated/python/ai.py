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
    attemptCount: int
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
    fallbackReason: str | None
    policyVersion: str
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


class GateEvaluations(TypedDict):
    G01: str
    G02: str
    G03: str
    G04: str
    G05: str
    G06: str
    G07: str
    G08: str
    G09: str
    G10: str
    G11: str


class MatchCandidate(TypedDict):
    skuId: str
    skuRevisionId: str
    skuCode: str
    skuRevisionNo: int
    brand: str
    exactMatch: bool
    bm25Rank: int | None
    denseRank: int | None
    fuzzyRank: int | None
    rrfScoreBps: int
    rerankerScoreBps: int
    calibratedPBps: int | None
    gates: GateEvaluations
    eligibleForAuto: bool
    rejectionReasons: list[str]


class RowMatchResult(TypedDict):
    rowId: str
    rowRevisionId: str
    sourceRowKey: str
    decision: str
    decisionReason: str
    selectedSkuId: str | None
    selectedSkuRevisionId: str | None
    calibratedPBps: int | None
    usedExactFastPath: bool
    usedSemanticRetrieval: bool
    reasonCodes: list[str]
    candidates: list[MatchCandidate]


class MatchSummary(TypedDict):
    totalRows: int
    autoMatchedCount: int
    needsReviewCount: int
    unmatchedCount: int
    rejectedConflictCount: int
    manualMatchedCount: int
    excludedCount: int
    retrievalDegraded: bool


class MatchRequest(TypedDict):
    documentId: str
    jobId: str
    runId: str
    tenantId: str
    workerId: str
    fenceToken: int
    policyVersion: str
    calibratedAutoEnabled: bool
    simulateQdrantOutage: NotRequired[bool]


class MatchReport(TypedDict):
    documentId: str
    runId: str
    policyVersion: str
    indexGeneration: str | None
    retrievalDegraded: bool
    modelVersion: str
    summary: MatchSummary
    rows: list[RowMatchResult]


class AiIndexRebuildRequest(TypedDict):
    tenantId: str
    jobId: str
    generationId: str
    workerId: str
    fenceToken: int
    simulateInterrupt: NotRequired[bool]
    simulateCountMismatch: NotRequired[bool]


class AiIndexRebuildReport(TypedDict):
    tenantId: str
    generationId: str
    collectionName: str
    status: str
    expectedActiveCount: int
    indexedCount: int
    checksum: str
    preservedPrevious: bool


class RunCopilotTurnInput(TypedDict):
    turnId: str
    message: str
    locale: str
    toolGrant: str
    allowedTools: list[str]
    deadline: str


class CopilotPlanResult(TypedDict):
    outcome: str
    steps: int


class AnalysisRequest(TypedDict):
    warehouseId: NotRequired[str | None]
    weekStartVn: NotRequired[str | None]
    asOf: NotRequired[str | None]
    budgetCapVnd: int
    requestId: NotRequired[str | None]


class AnalysisScope(TypedDict):
    warehouseId: NotRequired[str | None]
    weekStartVn: NotRequired[str | None]
    requestId: NotRequired[str | None]
    asOf: str


class EvidenceRef(TypedDict):
    label: str
    href: str
    asOf: str
    revision: NotRequired[str]
    sourceType: NotRequired[str]


class EligibleOffer(TypedDict):
    offerId: str
    offerRevisionId: str
    supplierId: str
    skuId: str
    skuRevisionId: str
    priceVnd: str
    taxBps: int
    discountVnd: str
    shippingVnd: NotRequired[str | None]
    moq: int
    availablePacks: NotRequired[int | None]
    leadDays: int
    validTo: str
    sourceDocumentId: NotRequired[str | None]
    eligible: bool


class AnalysisFinding(TypedDict):
    code: str
    severity: str
    message: str
    sourceRef: NotRequired[str]


class DecisionAllocation(TypedDict):
    requestLineId: str
    offerId: str
    offerRevisionId: str
    supplierId: str
    skuId: str
    skuRevisionId: str
    skuCode: NotRequired[str]
    qtyPacks: int
    lineTotalVnd: str


class DecisionShortfall(TypedDict):
    requestLineId: str
    skuId: str
    requestedPacks: int
    allocatedPacks: int
    shortfallPacks: int
    reason: NotRequired[str]


class ExcludedOfferSummary(TypedDict):
    offerRevisionId: str
    reasons: list[str]


class ExcludedLotSummary(TypedDict):
    lotId: str
    reason: str


class DecisionPacket(TypedDict):
    status: str
    certificate: str
    scope: AnalysisScope
    asOf: str
    budgetCapVnd: int
    totalVnd: NotRequired[str | None]
    remainingBudgetVnd: NotRequired[str | None]
    objectiveNum: NotRequired[int]
    objectiveDen: NotRequired[int]
    isMultiSupplier: bool
    draftEligible: bool
    allocations: list[DecisionAllocation]
    shortfalls: NotRequired[list[DecisionShortfall]]
    excludedOffers: NotRequired[list[ExcludedOfferSummary]]
    excludedLots: NotRequired[list[ExcludedLotSummary]]
    unprocessedDocuments: NotRequired[list[str]]
    reasons: list[str]
    permittedScope: list[str]
    nextSteps: list[str]
    evidenceRefs: list[EvidenceRef]
    readCount: int
    permittedCount: int
    truncated: bool
    inventoryRevision: NotRequired[str | None]
    scopeSnapshotHash: NotRequired[str | None]


class RunResearchCopilotTurnInput(TypedDict):
    turnId: str
    message: str
    locale: str
    toolGrant: str
    allowedTools: list[str]
    deadline: str
    architecture: str
    maxModelTurns: int
    analysisRequest: NotRequired[AnalysisRequest]


class ResearchCopilotPlanResult(TypedDict):
    outcome: str
    architecture: str
    modelTurns: int
    toolCalls: int
    graphSteps: int
    inputTokens: int
    outputTokens: int
    decisionPacket: NotRequired[DecisionPacket]
    findings: list[AnalysisFinding]
    evidenceRefs: list[EvidenceRef]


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

    def matchDocumentRows(
        self,
        body: MatchRequest,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/ai/v1/match"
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

    def rebuildAiCatalogIndex(
        self,
        body: AiIndexRebuildRequest,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/ai/v1/index/rebuild"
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

    def runCopilotTurn(
        self,
        body: RunCopilotTurnInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/copilot/turn"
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

    def runResearchCopilotTurn(
        self,
        body: RunResearchCopilotTurnInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/copilot/research/turn"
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
