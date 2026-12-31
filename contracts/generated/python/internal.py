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
    observations: NotRequired[list[StageObservation]]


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
    repairUsed: bool
    policyVersion: str
    errorCode: str | None
    createdAt: str


class DocumentExtractionResultInput(TypedDict):
    jobId: str
    runId: str
    workerId: str
    fenceToken: int
    inputHash: str
    extractionMethod: str
    extractionStatus: str
    confidenceBps: int
    parserVersion: str
    modelVersion: str
    promptVersion: str
    header: ExtractedHeader
    pages: list[ExtractedPage]
    rows: list[ExtractedRow]
    evidenceAnchors: list[EvidenceAnchor]
    warnings: list[str]
    promptInjectionFlags: list[str]
    issues: list[ExtractionIssue]
    retryable: bool
    observations: NotRequired[list[StageObservation]]


class DocumentExtractionRecorded(TypedDict):
    documentId: str
    documentStatus: str
    runId: str
    jobId: str
    jobState: str
    rowCount: int
    pageCount: int


class AiBudgetReserveInput(TypedDict):
    tenantId: str
    jobId: str | None
    callId: str
    provider: str
    model: str
    estimatedTokens: int
    day: NotRequired[str | None]


class AiBudgetReservation(TypedDict):
    allowed: bool
    reason: str | None
    day: str
    dailyTokenCap: int
    reservedTokens: int
    remainingTokens: int
    reservationId: str | None


class AiUsageRecordInput(TypedDict):
    tenantId: str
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


class DocumentArtifactUploaded(TypedDict):
    artifactId: str
    documentId: str
    objectKey: str
    artifactName: str
    kind: str
    contentType: str
    sizeBytes: int
    sha256: str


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


class DocumentMatchResultInput(TypedDict):
    jobId: str
    runId: str
    workerId: str
    fenceToken: int
    inputHash: str
    policyVersion: str
    indexGeneration: str | None
    retrievalDegraded: bool
    modelVersion: str
    rows: list[RowMatchResult]
    observations: NotRequired[list[StageObservation]]


class DocumentMatchRecorded(TypedDict):
    documentId: str
    documentStatus: str
    matchRunId: str
    jobId: str
    jobState: str
    summary: MatchSummary


class CatalogIndexComponent(TypedDict):
    ingredientCode: str
    ingredientNames: NotRequired[list[str]]
    amount: str
    unit: str
    denominatorAmount: str
    denominatorUnit: str


class MatchCandidateLookupInput(TypedDict):
    workerId: str
    fenceToken: int
    rowOffset: NotRequired[int]
    skuIds: NotRequired[list[str]]


class MatchCandidateLookupRow(TypedDict):
    rowId: str
    exactSkuId: str | None
    exactConflict: bool
    fuzzySkuIds: list[str]


class MatchCandidateLookup(TypedDict):
    activeGenerationId: str | None
    collectionName: str | None
    rows: list[MatchCandidateLookupRow]
    items: list[CatalogIndexSkuItem]


class CatalogIndexSkuItem(TypedDict):
    skuId: str
    skuRevisionId: str
    skuRevisionNo: int
    skuCode: str
    brand: str
    genericName: str
    dosageForm: str
    route: str
    releaseType: str
    manufacturerCode: str
    packOrderUnit: str
    packBaseUnit: str
    packBaseUnitsPerOrderPack: int
    status: str
    identitySignature: str
    components: list[CatalogIndexComponent]
    verifiedIdentifiers: list[str]
    verifiedAliases: list[str]


class CatalogIndexSnapshot(TypedDict):
    tenantId: str
    activeSkuCount: int
    archivedSkuCount: int
    checksum: str
    watermarkAt: str
    items: list[CatalogIndexSkuItem]


class IndexGenerationPromoteInput(TypedDict):
    tenantId: str
    jobId: str
    workerId: str
    fenceToken: int
    collectionName: str
    expectedActiveCount: int
    indexedCount: int
    checksum: str
    embeddingModel: str
    sparseModel: str
    rerankerModel: str


class IndexGenerationPromoted(TypedDict):
    generationId: str
    status: str
    activeGeneration: str | None
    preservedPrevious: bool
    reason: str | None


class CopilotToolInput(TypedDict):
    arguments: dict[str, object]


class CopilotToolSource(TypedDict):
    label: str
    href: str
    asOf: str


class CopilotToolResult(TypedDict):
    asOf: str
    data: dict[str, object]
    sourceRefs: list[CopilotToolSource]
    warnings: list[str]
    truncated: bool


class EvalResultInput(TypedDict):
    tenantId: str
    runId: str
    manifest: str


class EvalReceipt(TypedDict):
    id: str
    version: int
    manifestSha256: str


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


class StageObservation(TypedDict):
    stage: str
    status: str
    durationMs: int
    calls: int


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

    def recordDocumentExtractionResult(
        self,
        documentId: str,
        body: DocumentExtractionResultInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/documents/{documentId}/extraction-result".replace(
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

    def reserveAiBudget(
        self,
        body: AiBudgetReserveInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/ai/budget/reserve"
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

    def recordAiUsage(
        self,
        body: AiUsageRecordInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/ai/usage"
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

    def uploadDocumentArtifact(
        self,
        documentId: str,
        artifactName: str,
        body: bytes,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/documents/{documentId}/artifacts/{artifactName}".replace(
            "{documentId}", quote(documentId, safe="")
        ).replace("{artifactName}", quote(artifactName, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = body
        request = Request(
            url,
            method="PUT",
            data=data,
            headers={"Content-Type": "application/octet-stream", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def recordDocumentMatchResult(
        self,
        documentId: str,
        body: DocumentMatchResultInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/documents/{documentId}/match-result".replace(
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

    def getCatalogIndexSnapshot(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/catalog/index-snapshot"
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

    def resolveMatchCandidates(
        self,
        jobId: str,
        body: MatchCandidateLookupInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/jobs/{jobId}/match-candidates".replace(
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

    def promoteCatalogIndexGeneration(
        self,
        generationId: str,
        body: IndexGenerationPromoteInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/catalog/index/generations/{generationId}/promote".replace(
            "{generationId}", quote(generationId, safe="")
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

    def runCopilotTool(
        self,
        toolName: str,
        body: CopilotToolInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/copilot/tools/{toolName}".replace(
            "{toolName}", quote(toolName, safe="")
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

    def recordEvalResult(
        self,
        body: EvalResultInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/internal/v1/eval-results"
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
