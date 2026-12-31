from __future__ import annotations
import json
from typing import TypedDict, NotRequired
from urllib.request import Request, urlopen
from urllib.parse import quote, urlencode


class DashboardSummary(TypedDict):
    asOf: str
    openPurchaseOrders: int
    postedReceipts: int
    purchaseOrdersAwaitingApproval: int
    invoiceExceptions: int
    reviewBacklog: int
    documentsReceived: int
    nearExpiryLots: int


class ProcurementReport(TypedDict):
    asOf: str
    startDate: str
    endDate: str
    orders: int
    openOrders: int
    committedVnd: str
    postedReceipts: int
    receivedPacks: int
    acceptedMerchandiseNetVnd: str
    acceptedInvoices: int
    invoicedVnd: str
    exceptions: int


class AIQualityReport(TypedDict):
    asOf: str
    startDate: str
    endDate: str
    documents: int
    currentMatchDecisions: int
    autoMatched: int
    humanReview: int
    aiCalls: int
    inputTokens: str
    outputTokens: str
    estimatedCostMicroUsd: str
    p95ProviderLatencyMs: int | None
    mode: str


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


class Empty(TypedDict):
    pass


class Selection(TypedDict):
    id: str


class NewOrganization(TypedDict):
    name: str
    slug: str


class Organization(TypedDict):
    id: str
    version: int
    name: str
    slug: str


class Grant(TypedDict):
    slug: str
    version: int
    id: str
    name: str
    roles: list[str]
    active: bool
    permissions: list[str]


class Profile(TypedDict):
    actor: dict[str, object]
    memberships: list[Grant]
    activeOrganization: str | None
    permissions: list[str]


class SettingsInput(TypedDict):
    name: str
    timezone: str
    language: str
    tokenLimit: int
    concurrency: int


class Settings(TypedDict):
    id: str
    version: int
    name: str
    timezone: str
    language: str
    tokenLimit: int
    concurrency: int
    currency: str
    demo: bool


class AddMember(TypedDict):
    email: str
    roles: list[str]


class EditMember(TypedDict):
    roles: list[str]
    active: bool


class Member(TypedDict):
    id: str
    version: int
    userId: str
    roles: list[str]
    active: bool
    name: str


class WarehouseInput(TypedDict):
    code: str
    name: str
    location: str
    active: bool


class Warehouse(TypedDict):
    id: str
    version: int
    code: str
    name: str
    location: str
    active: bool


class PolicyInput(TypedDict):
    name: str
    threshold: str
    approvers: int


class Policy(TypedDict):
    id: str
    version: int
    name: str
    threshold: str
    approvers: int
    active: bool
    enabledAt: str | None


class Audit(TypedDict):
    id: str
    version: int
    actorId: str
    action: str
    entity: str
    entityId: str
    reason: str
    requestId: str
    traceId: str
    createdAt: str
    diff: dict[str, object]


class Component(TypedDict):
    ingredientCode: str
    amount: str
    unit: str
    denominatorAmount: str
    denominatorUnit: str


class PackLevel(TypedDict):
    unit: str
    count: int
    child: str


class Pack(TypedDict):
    orderUnit: str
    baseUnit: str
    baseUnitsPerOrderPack: int
    levels: list[PackLevel]


class Identifier(TypedDict):
    kind: str
    value: str
    verified: bool


class SKUInput(TypedDict):
    skuCode: str
    brand: str
    genericName: NotRequired[str]
    familyCode: NotRequired[str]
    manufacturerCode: str
    dosageForm: str
    route: str
    releaseType: str
    provenance: str
    status: str
    components: list[Component]
    pack: Pack
    identifiers: list[Identifier]


class SKU(TypedDict):
    id: str
    version: int
    skuCode: str
    brand: str
    genericName: NotRequired[str]
    familyCode: NotRequired[str]
    manufacturerCode: str
    dosageForm: str
    route: str
    releaseType: str
    provenance: str
    status: str
    components: list[Component]
    pack: Pack
    identifiers: list[Identifier]
    revision: int
    revisionId: str
    identitySignature: str
    quality: list[str]


class TaxonInput(TypedDict):
    code: str
    name: str
    country: NotRequired[str]
    aliases: NotRequired[list[str]]


class Taxon(TypedDict):
    id: str
    version: int
    code: str
    name: str
    country: NotRequired[str]
    aliases: NotRequired[list[str]]


class AliasInput(TypedDict):
    skuId: str
    rawAlias: str
    supplierId: NotRequired[str]


class Alias(TypedDict):
    id: str
    version: int
    skuId: str
    rawAlias: str
    supplierId: NotRequired[str]
    status: str
    proposedBy: str
    verifiedBy: str | None
    identitySignature: str


class ImportRow(TypedDict):
    rowNumber: int
    code: str
    status: str
    issues: list[str]
    outcome: str
    skuId: NotRequired[str]


class ImportSummary(TypedDict):
    valid: int
    warning: int
    invalid: int
    committed: int
    unchanged: int
    excluded: int
    conflict: int
    pending: int


class ImportInput(TypedDict):
    filename: str
    mappingVersion: str
    contentBase64: str


class ImportCommit(TypedDict):
    selectedRows: list[int]
    chunkSize: NotRequired[int]


class CatalogImport(TypedDict):
    id: str
    version: int
    status: str
    filename: str
    checksum: str
    mappingVersion: str
    rows: list[ImportRow]
    summary: ImportSummary


class ExportInput(TypedDict):
    status: NotRequired[str]
    q: NotRequired[str]


class CatalogExport(TypedDict):
    id: str
    version: int
    status: str
    expiresAt: str
    csv: NotRequired[str]


class SupplierInput(TypedDict):
    code: str
    name: str
    status: str
    contact: NotRequired[str]
    externalRef: NotRequired[str]
    leadDays: int
    warehouseIds: NotRequired[list[str]]
    notes: NotRequired[str]


class Supplier(TypedDict):
    id: str
    version: int
    code: str
    name: str
    status: str
    contact: NotRequired[str]
    externalRef: NotRequired[str]
    leadDays: int
    warehouseIds: NotRequired[list[str]]
    notes: NotRequired[str]


class MappingInput(TypedDict):
    supplierSkuCode: str
    skuId: str
    source: str
    skuRevisionId: NotRequired[str]


class Mapping(TypedDict):
    id: str
    version: int
    supplierSkuCode: str
    skuId: str
    source: str
    skuRevisionId: NotRequired[str]
    status: str
    proposedBy: str
    verifiedBy: str | None
    identitySignature: str
    supplierId: NotRequired[str]


class VerifyMapping(TypedDict):
    reason: str


class OfferInput(TypedDict):
    supplierId: str
    skuId: str
    skuRevisionId: str
    supplierSkuCode: str
    orderUnit: str
    baseUnitsPerOrderPack: int
    priceVnd: str
    taxBps: int
    moq: int
    availablePacks: NotRequired[int | None]
    validFrom: str
    validTo: str
    leadDays: int
    source: str
    shippingVnd: NotRequired[str | None]
    discountVnd: NotRequired[str]
    status: NotRequired[str]


class Offer(TypedDict):
    id: str
    version: int
    supplierId: str
    skuId: str
    skuRevisionId: str
    supplierSkuCode: str
    orderUnit: str
    baseUnitsPerOrderPack: int
    priceVnd: str
    taxBps: int
    moq: int
    availablePacks: int | None
    validFrom: str
    validTo: str
    leadDays: int
    source: str
    shippingVnd: str | None
    discountVnd: str
    status: str
    revisionId: str
    revision: int
    currency: NotRequired[str]


class ExpectedRevision(TypedDict):
    offerId: str
    revisionId: str


class Allocation(TypedDict):
    offerId: str
    revisionId: str
    qtyPacks: int
    totalVnd: str | None


class ComparedOffer(TypedDict):
    offerId: str
    revisionId: str
    supplierId: str
    priceVnd: str
    netVnd: str | None
    taxVnd: str | None
    shippingVnd: str | None
    totalVnd: str | None
    leadDays: int
    validTo: str
    availablePacks: int | None
    requiresConfirmation: bool
    eligible: bool
    reason: str


class CompareInput(TypedDict):
    skuId: str
    qtyPacks: int
    warehouseId: str
    expectedRevisions: NotRequired[list[ExpectedRevision]]


class Comparison(TypedDict):
    skuId: str
    qtyPacks: int
    warehouseId: str
    asOf: str
    offers: list[ComparedOffer]
    allocations: list[Allocation]
    feasible: bool


class DocumentUploadUrlInput(TypedDict):
    filename: str
    contentType: str
    sizeBytes: int
    declaredType: str
    supplierId: NotRequired[str | None]
    clientSha256: NotRequired[str | None]


class CapabilityUpload(TypedDict):
    method: str
    url: str
    path: str
    token: str
    expiresAt: str
    expiresInSeconds: int
    maxBytes: int
    requiredHeaders: dict[str, object]


class CapabilityDownload(TypedDict):
    documentId: str
    method: str
    url: str
    path: str
    token: str
    contentType: str
    filename: str
    expiresAt: str
    expiresInSeconds: int


class Document(TypedDict):
    id: str
    version: int
    filename: str
    declaredType: str
    contentType: str
    detectedMime: str | None
    sizeBytes: int
    sha256: str | None
    status: str
    supplierId: str | None
    duplicateOfId: str | None
    uploadedBy: str
    pageCount: int | None
    rejectionReason: str | None
    createdAt: str
    updatedAt: str


class DocumentUploadInit(TypedDict):
    document: Document
    upload: CapabilityUpload


class DocumentUploadReceipt(TypedDict):
    documentId: str
    objectKey: str
    sizeBytes: int
    sha256: str
    contentType: str
    uploadedAt: str


class DocumentFinalizeInput(TypedDict):
    sha256: NotRequired[str | None]
    allowDuplicate: NotRequired[bool]


class DocumentPage(TypedDict):
    id: str
    documentId: str
    pageNo: int
    widthPx: int | None
    heightPx: int | None
    checksum: str | None
    artifactKey: str | None
    createdAt: str


class FileScanResult(TypedDict):
    id: str
    documentId: str
    jobId: str
    verdict: str
    detectedMime: str
    serverSha256: str
    sizeBytes: int
    pageCount: int | None
    reasonCodes: list[str]
    scannerVersion: str
    createdAt: str


class Job(TypedDict):
    id: str
    version: int
    entityType: str
    entityId: str
    runId: str
    stage: str
    chunkId: str
    queue: str
    state: str
    generation: int
    fenceToken: int
    attemptCount: int
    maxAttempts: int
    leaseOwner: str | None
    leaseUntil: str | None
    dueAt: str
    lastDispatchedAt: str | None
    inputHash: str
    lastErrorCode: str | None
    lastErrorMessage: str | None
    traceId: str
    requestedBy: str
    createdAt: str
    updatedAt: str


class JobAttempt(TypedDict):
    id: str
    jobId: str
    attemptNo: int
    fenceToken: int
    workerId: str
    outcome: str
    errorCode: str | None
    errorMessage: str | None
    startedAt: str
    finishedAt: str | None


class DocumentFinalizeResult(TypedDict):
    document: Document
    job: Job
    duplicateOfId: str | None


class DocumentDetail(TypedDict):
    document: Document
    pages: list[DocumentPage]
    scanResults: list[FileScanResult]
    jobs: list[Job]


class JobDetail(TypedDict):
    job: Job
    attempts: list[JobAttempt]


class JobActionInput(TypedDict):
    reason: str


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


class DocumentRun(TypedDict):
    id: str
    documentId: str
    runNo: int
    status: str
    extractionMethod: str
    parserVersion: str
    modelVersion: str
    promptVersion: str
    isCurrent: bool
    createdAt: str
    completedAt: str | None


class ExtractionSummary(TypedDict):
    extractionMethod: str
    extractionStatus: str
    confidenceBps: int
    pageCount: int
    rowCount: int
    blockingIssueCount: int
    warningCount: int
    warnings: list[str]
    promptInjectionFlags: list[str]
    issues: list[ExtractionIssue]


class DocumentExtracted(TypedDict):
    document: Document
    runs: list[DocumentRun]
    headers: list[ExtractedHeader]
    pages: list[ExtractedPage]
    extractedRows: list[ExtractedRow]
    evidenceAnchors: list[EvidenceAnchor]
    extractionSummary: ExtractionSummary


class AiUsageSummary(TypedDict):
    day: str
    dailyTokenCap: int
    usedInputTokens: int
    usedOutputTokens: int
    reservedTokens: int
    remainingTokens: int
    totalCalls: int
    estimatedCostMicroUsd: int
    events: list[AiUsageEvent]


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


class RematchInput(TypedDict):
    reason: str


class IndexRebuildInput(TypedDict):
    reason: str


class DocumentMatches(TypedDict):
    documentId: str
    runId: str | None
    policyVersion: str
    indexGeneration: str | None
    calibratedAutoEnabled: bool
    summary: MatchSummary
    rows: list[RowMatchResult]


class CatalogIndexStatus(TypedDict):
    activeGenerationId: str | None
    activeGeneration: str | None
    collectionName: str | None
    status: str
    indexedSkuCount: int
    activeSkuCount: int
    lagCount: int
    stale: bool
    lastPromotedAt: str | None
    embeddingModel: str
    sparseModel: str
    rerankerModel: str


class ReviewTask(TypedDict):
    id: str
    version: int
    documentId: str
    documentFilename: str
    rowId: str
    rowRevisionId: str
    sourceRowKey: str
    status: str
    priority: int
    reasonCodes: list[str]
    claimedBy: str | None
    claimedByName: str | None
    leaseUntil: str | None
    selectedSkuId: str | None
    selectedSkuRevisionId: str | None
    exclusionCode: str | None
    resolutionReason: str | None
    resolvedBy: str | None
    resolvedAt: str | None
    createdAt: str
    updatedAt: str


class ReviewAction(TypedDict):
    id: str
    taskId: str
    actorId: str
    actionType: str
    rowRevisionId: str | None
    selectedSkuId: str | None
    reason: str
    metadata: dict[str, object]
    createdAt: str


class ReviewTaskDetail(TypedDict):
    task: ReviewTask
    document: Document
    row: ExtractedRow
    revisions: list[ExtractedRow]
    evidenceAnchors: list[EvidenceAnchor]
    matchCandidates: list[MatchCandidate]
    actions: list[ReviewAction]


class ReviewClaimInput(TypedDict):
    leaseMinutes: NotRequired[int]


class ReviewActionReasonInput(TypedDict):
    reason: str


class RowCorrectionInput(TypedDict):
    rawName: NotRequired[str | None]
    normalizedName: NotRequired[str | None]
    supplierSku: NotRequired[str | None]
    barcode: NotRequired[str | None]
    brand: NotRequired[str | None]
    ingredientsRaw: NotRequired[list[str]]
    strengthRaw: NotRequired[list[str]]
    dosageForm: NotRequired[str | None]
    route: NotRequired[str | None]
    releaseType: NotRequired[str | None]
    manufacturer: NotRequired[str | None]
    packRaw: NotRequired[str | None]
    qtyPacks: NotRequired[int | None]
    orderUnit: NotRequired[str | None]
    unitPriceVnd: NotRequired[str | None]
    priceBasis: NotRequired[str | None]
    taxBps: NotRequired[int | None]
    evidenceIds: NotRequired[list[str]]
    reason: str
    triggerRematch: bool


class RowCorrectionResult(TypedDict):
    task: ReviewTask
    row: ExtractedRow
    rematchJobId: str | None


class ReviewDecisionInput(TypedDict):
    decision: str
    skuId: NotRequired[str | None]
    exclusionCode: NotRequired[str | None]
    reason: str


class ReviewDecisionResult(TypedDict):
    task: ReviewTask
    documentStatus: str
    decision: str
    selectedSkuId: str | None
    selectedSkuRevisionId: str | None
    failedGates: list[str]


class DocumentApplyInput(TypedDict):
    reason: str
    validFrom: NotRequired[str | None]
    validTo: NotRequired[str | None]
    leadDays: NotRequired[int | None]
    shippingVnd: NotRequired[str | None]
    quoteDate: NotRequired[str | None]
    warehouseId: NotRequired[str | None]
    needByDate: NotRequired[str | None]
    poId: NotRequired[str | None]
    invoiceNo: NotRequired[str | None]
    invoiceDate: NotRequired[str | None]
    missingTaxBps: NotRequired[int]


class DocumentApplyResult(TypedDict):
    documentId: str
    documentStatus: str
    declaredType: str
    appliedRowCount: int
    excludedRowCount: int
    createdOfferIds: list[str]
    updatedOfferIds: list[str]
    alreadyApplied: bool
    createdPurchaseRequestId: NotRequired[str | None]
    createdInvoiceId: NotRequired[str | None]


class ProcurementReasonInput(TypedDict):
    reason: str


class PurchaseRequestLineInput(TypedDict):
    skuId: str
    requestedPacks: int
    needByDate: NotRequired[str | None]
    notes: NotRequired[str | None]


class CreatePurchaseRequestInput(TypedDict):
    warehouseId: str
    title: str
    needByDate: NotRequired[str | None]
    notes: NotRequired[str | None]
    sourceDocumentId: NotRequired[str | None]
    lines: list[PurchaseRequestLineInput]


class PurchaseRequestLine(TypedDict):
    id: str
    requestId: str
    lineNo: int
    skuId: str
    skuRevisionId: str
    skuCode: str
    skuName: str
    orderUnit: str
    baseUnitsPerOrderPack: int
    requestedPacks: int
    allocatedPacks: int
    remainingPacks: int
    needByDate: str | None
    sourceDocumentId: str | None
    sourceRowId: str | None
    notes: str | None


class PurchaseRequest(TypedDict):
    id: str
    requestNo: str
    version: int
    warehouseId: str
    warehouseName: str
    title: str
    status: str
    needByDate: str | None
    sourceDocumentId: str | None
    notes: str | None
    lineCount: int
    totalRequestedPacks: int
    totalAllocatedPacks: int
    createdBy: str
    createdAt: str
    updatedAt: str


class SourcingCandidateOffer(TypedDict):
    offerId: str
    offerRevisionId: str
    supplierId: str
    supplierCode: str
    supplierName: str
    skuId: str
    skuRevisionId: str
    orderUnit: str
    baseUnitsPerOrderPack: int
    priceVndPerOrderPack: str
    taxBps: int
    discountVnd: str
    shippingVnd: str
    moq: int
    availableQtySnapshot: int | None
    leadDays: int
    validFrom: str
    validTo: str
    eligible: bool
    ineligibilityReasons: list[str]
    availabilityUnknown: bool
    sourceDocumentId: NotRequired[str]
    sourceRowId: NotRequired[str]
    shippingUnknown: NotRequired[bool]
    taxUnknown: NotRequired[bool]
    trackRecord: NotRequired[SupplierTrackRecord]


class SourcingAllocationItem(TypedDict):
    requestLineId: str
    skuId: str
    offerId: str
    offerRevisionId: str
    supplierId: str
    supplierName: str
    allocatedPacks: int
    priceVndPerOrderPack: str
    taxBps: int
    lineSubtotalVnd: str
    lineTaxVnd: str
    lineTotalVnd: str
    leadDays: int
    discountVnd: NotRequired[str]
    shippingVnd: NotRequired[str]
    landedTotalVnd: NotRequired[str]


class SourcingPreviewLine(TypedDict):
    requestLineId: str
    skuId: str
    skuCode: str
    skuName: str
    requestedPacks: int
    remainingPacks: int
    candidates: list[SourcingCandidateOffer]
    proposedAllocations: list[SourcingAllocationItem]
    unallocatedPacks: int
    warnings: list[str]
    availableBaseUnits: NotRequired[str]
    baseUnitsPerOrderPack: NotRequired[int]
    orderUnit: NotRequired[str]
    otherOpenRequests: NotRequired[int]
    openOrderedPacks: NotRequired[str]
    expiringBaseUnits: NotRequired[str]


class SourcingPreviewAllocationOverride(TypedDict):
    requestLineId: str
    offerId: str
    offerRevisionId: str
    allocatedPacks: int


class SourcingPreviewInput(TypedDict):
    strategy: str
    asOfDate: NotRequired[str | None]
    allocations: NotRequired[list[SourcingPreviewAllocationOverride]]
    budgetVnd: NotRequired[str]


class SourcingPlanPreview(TypedDict):
    requestId: str
    strategy: str
    asOfDate: str
    lines: list[SourcingPreviewLine]
    subtotalVnd: str
    discountVnd: str
    netTotalVnd: str
    taxVnd: str
    shippingVnd: str
    totalVnd: str
    supplierCount: int
    warnings: list[str]
    budgetVnd: NotRequired[str]
    recommendationHash: NotRequired[str]
    remainingBudgetVnd: NotRequired[str]
    requestVersion: NotRequired[int]
    fastestTotalVnd: NotRequired[str]
    savingsVnd: NotRequired[str]


class CommitSourcingAllocationInput(TypedDict):
    requestLineId: str
    offerId: str
    offerRevisionId: str
    allocatedPacks: int


class CommitSourcingPlanInput(TypedDict):
    strategy: str
    notes: NotRequired[str | None]
    allocations: list[CommitSourcingAllocationInput]
    budgetVnd: NotRequired[str]
    recommendationHash: NotRequired[str]


class SourcingPlanSummary(TypedDict):
    id: str
    requestId: str
    strategy: str
    status: str
    totalVnd: str
    allocationCount: int
    createdBy: str
    createdAt: str
    budgetVnd: NotRequired[str]
    recommendationHash: NotRequired[str]


class PurchaseOrderLineInput(TypedDict):
    skuId: str
    offerId: NotRequired[str | None]
    offerRevisionId: NotRequired[str | None]
    sourceRequestLineId: NotRequired[str | None]
    qtyPacks: int
    unitPriceVnd: str
    taxBps: int
    discountVnd: NotRequired[str]
    notes: NotRequired[str | None]


class CreatePurchaseOrderInput(TypedDict):
    supplierId: str
    warehouseId: str
    sourceRequestId: NotRequired[str | None]
    shippingVnd: NotRequired[str]
    notes: NotRequired[str | None]
    lines: list[PurchaseOrderLineInput]


class UpdatePurchaseOrderInput(TypedDict):
    warehouseId: NotRequired[str | None]
    shippingVnd: NotRequired[str | None]
    notes: NotRequired[str | None]
    lines: NotRequired[list[PurchaseOrderLineInput]]


class PurchaseOrderLine(TypedDict):
    id: str
    purchaseOrderId: str
    revisionId: str
    lineNo: int
    skuId: str
    skuRevisionId: str
    skuCode: str
    skuName: str
    offerId: str | None
    offerRevisionId: str | None
    sourceRequestLineId: str | None
    orderUnit: str
    baseUnitsPerOrderPack: int
    qtyPacks: int
    baseUnits: int
    unitPriceVnd: str
    taxBps: int
    discountVnd: str
    lineSubtotalVnd: str
    lineNetVnd: str
    lineTaxVnd: str
    lineTotalVnd: str
    notes: str | None


class PurchaseOrderRevision(TypedDict):
    id: str
    purchaseOrderId: str
    revisionNo: int
    snapshotHash: str
    formulaVersion: str
    currency: str
    subtotalVnd: str
    discountVnd: str
    netTotalVnd: str
    taxVnd: str
    shippingVnd: str
    totalVnd: str
    requiredApprovals: int
    approvalPolicyId: str | None
    createdBy: str
    createdAt: str


class PurchaseOrderApprovalStep(TypedDict):
    id: str
    purchaseOrderId: str
    revisionId: str
    stepNo: int
    requiredRole: str
    status: str
    approverId: str | None
    approverName: str | None
    reason: str | None
    decidedAt: str | None


class DispatchAttempt(TypedDict):
    id: str
    purchaseOrderId: str
    revisionId: str
    simulationKey: str
    status: str
    externalRef: str | None
    payloadDigest: str
    errorCode: str | None
    simulation: bool
    attemptedBy: str
    createdAt: str
    updatedAt: str


class PurchaseOrder(TypedDict):
    id: str
    poNo: str
    version: int
    revisionNo: int
    currentRevisionId: str
    snapshotHash: str
    supplierId: str
    supplierCode: str
    supplierName: str
    warehouseId: str
    warehouseName: str
    sourceRequestId: str | None
    status: str
    currency: str
    subtotalVnd: str
    discountVnd: str
    netTotalVnd: str
    taxVnd: str
    shippingVnd: str
    totalVnd: str
    requiredApprovals: int
    completedApprovals: int
    externalRef: str | None
    simulationBanner: str
    createdBy: str
    lastEditedBy: str
    submittedBy: str | None
    submittedAt: str | None
    approvedAt: str | None
    dispatchedAt: str | None
    notes: str | None
    createdAt: str
    updatedAt: str


class PurchaseOrderDetail(TypedDict):
    purchaseOrder: PurchaseOrder
    currentRevision: PurchaseOrderRevision
    lines: list[PurchaseOrderLine]
    approvalSteps: list[PurchaseOrderApprovalStep]
    dispatchAttempts: list[DispatchAttempt]
    simulationBanner: str


class PurchaseRequestDetail(TypedDict):
    purchaseRequest: PurchaseRequest
    lines: list[PurchaseRequestLine]
    sourcingPlans: list[SourcingPlanSummary]
    purchaseOrders: list[PurchaseOrder]


class SourcingCommitResult(TypedDict):
    plan: SourcingPlanSummary
    purchaseRequest: PurchaseRequest
    purchaseOrders: list[PurchaseOrder]
    alreadyCommitted: bool


class SubmitPurchaseOrderInput(TypedDict):
    notes: NotRequired[str | None]


class ApprovalDecisionInput(TypedDict):
    snapshotHash: str
    reason: str


class DispatchPurchaseOrderInput(TypedDict):
    reason: str
    simulateTimeout: NotRequired[bool]


class DispatchPurchaseOrderResult(TypedDict):
    purchaseOrder: PurchaseOrder
    attempt: DispatchAttempt
    reconciled: bool
    simulationBanner: str


class ApprovalQueueItem(TypedDict):
    stepId: str
    purchaseOrderId: str
    poNo: str
    poVersion: int
    revisionId: str
    revisionNo: int
    snapshotHash: str
    supplierName: str
    warehouseName: str
    totalVnd: str
    stepNo: int
    requiredApprovals: int
    completedApprovals: int
    requiredRole: str
    status: str
    submittedBy: str | None
    submittedAt: str | None
    canApprove: bool
    blockReason: str | None


class GoodsReceiptLineInput(TypedDict):
    poLineId: str
    receivedPacks: int
    lotNumber: str
    expiryDate: str
    disposition: str
    inspectionNote: NotRequired[str | None]


class CreateGoodsReceiptInput(TypedDict):
    purchaseOrderId: str
    warehouseId: str
    deliveryNoteRef: NotRequired[str | None]
    notes: NotRequired[str | None]
    lines: list[GoodsReceiptLineInput]


class PostGoodsReceiptInput(TypedDict):
    reason: NotRequired[str | None]


class GoodsReceiptLine(TypedDict):
    id: str
    receiptId: str
    poLineId: str
    lineNo: int
    skuId: str
    skuRevisionId: str
    skuCode: str
    skuName: str
    orderUnit: str
    baseUnitsPerOrderPack: int
    receivedPacks: int
    baseUnits: int
    lotId: str | None
    lotNumber: str
    expiryDate: str
    disposition: str
    inspectionNote: str | None


class GoodsReceipt(TypedDict):
    id: str
    receiptNo: str
    version: int
    purchaseOrderId: str
    poNo: str
    supplierId: str
    warehouseId: str
    warehouseName: str
    status: str
    deliveryNoteRef: str | None
    notes: str | None
    totalReceivedPacks: int
    acceptedBaseUnits: int
    quarantinedBaseUnits: int
    rejectedBaseUnits: int
    createdBy: str
    postedBy: str | None
    postedAt: str | None
    createdAt: str
    updatedAt: str


class GoodsReceiptDetail(TypedDict):
    receipt: GoodsReceipt
    lines: list[GoodsReceiptLine]
    poStatus: str


class InventoryStockBalance(TypedDict):
    warehouseId: str
    warehouseName: str
    skuId: str
    skuCode: str
    skuName: str
    baseUnit: str
    physicalBaseUnits: int
    availableBaseUnits: int
    quarantinedBaseUnits: int
    expiredBaseUnits: int
    damagedBaseUnits: int
    lotCount: int
    earliestExpiryDate: str | None


class InventoryLot(TypedDict):
    id: str
    version: int
    warehouseId: str
    warehouseName: str
    skuId: str
    skuCode: str
    skuName: str
    lotNumber: str
    expiryDate: str
    disposition: str
    physicalBaseUnits: int
    availableBaseUnits: int
    isExpired: bool
    sourceReceiptId: str | None
    createdAt: str
    updatedAt: str


class StockMovement(TypedDict):
    id: str
    warehouseId: str
    lotId: str
    skuId: str
    movementType: str
    deltaBaseUnits: int
    balanceAfterBaseUnits: int
    sourceType: str
    sourceId: str
    reason: str | None
    actorId: str
    createdAt: str


class UpdateLotDispositionInput(TypedDict):
    disposition: str
    reason: str


class CreateInventoryAdjustmentInput(TypedDict):
    warehouseId: str
    lotId: str
    adjustmentType: str
    deltaBaseUnits: int
    reason: str


class InventoryAdjustment(TypedDict):
    id: str
    version: int
    warehouseId: str
    lotId: str
    skuId: str
    lotNumber: str
    adjustmentType: str
    deltaBaseUnits: int
    status: str
    reason: str
    requestedBy: str
    decidedBy: str | None
    decisionReason: str | None
    decidedAt: str | None
    createdAt: str
    updatedAt: str


class CreateInventoryReturnInput(TypedDict):
    purchaseOrderId: str
    receiptId: str
    warehouseId: str
    lotId: str
    returnBaseUnits: int
    reason: str


class InventoryReturn(TypedDict):
    id: str
    version: int
    returnNo: str
    purchaseOrderId: str
    receiptId: str
    warehouseId: str
    lotId: str
    skuId: str
    returnBaseUnits: int
    status: str
    reason: str
    requestedBy: str
    decidedBy: str | None
    decisionReason: str | None
    decidedAt: str | None
    createdAt: str
    updatedAt: str


class SupplierInvoiceLineInput(TypedDict):
    skuId: str
    poLineId: NotRequired[str | None]
    billedPacks: int
    unitPriceVnd: str
    taxBps: int
    discountVnd: NotRequired[str]
    notes: NotRequired[str | None]


class CreateSupplierInvoiceInput(TypedDict):
    supplierId: str
    purchaseOrderId: NotRequired[str | None]
    sourceDocumentId: NotRequired[str | None]
    invoiceNo: str
    invoiceDate: str
    shippingVnd: NotRequired[str]
    notes: NotRequired[str | None]
    lines: list[SupplierInvoiceLineInput]


class SupplierInvoiceLine(TypedDict):
    id: str
    invoiceId: str
    lineNo: int
    skuId: str
    skuCode: str
    skuName: str
    poLineId: str | None
    billedPacks: int
    unitPriceVnd: str
    taxBps: int
    discountVnd: str
    lineSubtotalVnd: str
    lineNetVnd: str
    lineTaxVnd: str
    lineTotalVnd: str
    notes: str | None


class InvoiceAllocation(TypedDict):
    id: str
    invoiceLineId: str
    poLineId: str
    receiptLineId: str
    allocatedPacks: int


class ReconciliationIssue(TypedDict):
    id: str
    invoiceId: str
    invoiceLineId: str | None
    issueCode: str
    severity: str
    waivable: bool
    status: str
    expectedValue: str | None
    actualValue: str | None
    detail: str
    resolvedBy: str | None
    resolutionReason: str | None
    resolvedAt: str | None


class SupplierInvoice(TypedDict):
    id: str
    version: int
    invoiceNo: str
    normalizedInvoiceNo: str
    supplierId: str
    supplierName: str
    purchaseOrderId: str | None
    sourceDocumentId: str | None
    invoiceDate: str
    status: str
    currency: str
    subtotalVnd: str
    discountVnd: str
    netTotalVnd: str
    taxVnd: str
    shippingVnd: str
    totalVnd: str
    blockingIssueCount: int
    paymentInitiated: bool
    createdBy: str
    acceptedBy: str | None
    acceptedAt: str | None
    notes: str | None
    createdAt: str
    updatedAt: str


class SupplierInvoiceDetail(TypedDict):
    invoice: SupplierInvoice
    lines: list[SupplierInvoiceLine]
    allocations: list[InvoiceAllocation]
    issues: list[ReconciliationIssue]


class ReconcileInvoiceInput(TypedDict):
    purchaseOrderId: NotRequired[str | None]


class ResolveInvoiceIssueInput(TypedDict):
    action: str
    reason: str


class PurchaseOrderCloseResult(TypedDict):
    purchaseOrder: PurchaseOrder
    receivedPacks: int
    acceptedInvoiceCount: int
    blockingReasons: list[str]


class CreateCopilotThreadInput(TypedDict):
    title: str


class StartCopilotTurnInput(TypedDict):
    message: str
    locale: str


class CopilotConfirmationInput(TypedDict):
    confirm: str


class CopilotThread(TypedDict):
    id: str
    title: str
    version: int
    createdAt: str
    updatedAt: str


class CopilotSource(TypedDict):
    label: str
    href: str
    asOf: str


class CopilotTurnEvent(TypedDict):
    id: int
    type: str
    at: str
    text: NotRequired[str]
    toolName: NotRequired[str]
    sources: NotRequired[list[CopilotSource]]
    proposalId: NotRequired[str]
    result: NotRequired[dict[str, object]]
    decisionPacket: NotRequired[DecisionPacket]


class CopilotTurn(TypedDict):
    id: str
    threadId: str
    message: str
    locale: str
    state: str
    version: int
    events: list[CopilotTurnEvent]
    createdAt: str


class CopilotThreadDetail(TypedDict):
    thread: CopilotThread
    turns: list[CopilotTurn]


class CopilotDraftLine(TypedDict):
    sourceRequestLineId: NotRequired[str]
    skuId: str
    skuRevisionId: str
    offerRevisionId: str
    skuCode: str
    qtyPacks: int
    netUnitPriceVnd: str
    discountVnd: str
    lineTaxVnd: str
    lineTotalVnd: str


class CopilotDraftPreview(TypedDict):
    sourceRequestId: NotRequired[str]
    sourceRequestVersion: NotRequired[int]
    supplierName: NotRequired[str]
    warehouseName: NotRequired[str]
    supplierId: str
    warehouseId: str
    lines: list[CopilotDraftLine]
    subtotalVnd: str
    taxVnd: str
    totalVnd: str
    currency: str
    statusAfterConfirmation: str
    discountVnd: str
    netTotalVnd: str
    shippingVnd: str
    weekStartVn: NotRequired[str]
    budgetCapVnd: NotRequired[str]
    scopeSnapshotHash: NotRequired[str]
    inventoryRevision: NotRequired[str]


class CopilotProposal(TypedDict):
    id: str
    threadId: str
    version: int
    state: str
    actionType: str
    expiresAt: str
    preview: CopilotDraftPreview
    requiresExplicitConfirmation: str
    purchaseOrderId: NotRequired[str]


class ReportExportInput(TypedDict):
    format: str
    startDate: NotRequired[str]
    endDate: NotRequired[str]
    warehouseId: NotRequired[str]
    supplierId: NotRequired[str]
    status: NotRequired[str]


class ReportExport(TypedDict):
    id: str
    jobId: str
    version: int
    state: str
    filters: ReportExportInput
    createdAt: str
    expiresAt: str
    downloadToken: NotRequired[str]


class EvalRunInput(TypedDict):
    datasetSha256: str
    configSha256: str
    commitSha: str
    manifestSha256: str


class EvalRun(TypedDict):
    id: str
    version: int
    state: str
    createdAt: str
    datasetSha256: str
    configSha256: str
    commitSha: str
    manifestSha256: str
    recordedAt: NotRequired[str]
    manifest: NotRequired[dict[str, object]]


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
    requestId: NotRequired[str]
    usableBaseUnits: NotRequired[str]


class DecisionShortfall(TypedDict):
    requestLineId: str
    skuId: str
    requestedPacks: int
    allocatedPacks: int
    shortfallPacks: int
    reason: NotRequired[str]
    requestId: NotRequired[str]
    usableBaseUnits: NotRequired[str]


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


class StartResearchCopilotTurnInput(TypedDict):
    message: str
    locale: str
    architecture: str
    maxModelTurns: NotRequired[int]
    analysisRequest: NotRequired[AnalysisRequest]
    goal: NotRequired[str]


class TraceStage(TypedDict):
    stage: str
    status: str
    durationMs: int
    calls: int


class TraceAttempt(TypedDict):
    attemptNo: int
    generation: int | None
    outcome: str
    startedAt: str
    finishedAt: str | None
    durationMs: int | None
    queueWaitMs: int | None
    errorClass: str | None
    errorCode: str | None
    observations: list[TraceStage]


class TraceJob(TypedDict):
    id: str
    stage: str
    state: str
    runId: str
    traceId: str | None
    generation: int
    createdAt: str
    attempts: list[TraceAttempt]
    attemptsTruncated: bool


class TraceUsage(TypedDict):
    calls: int
    inputTokens: int
    outputTokens: int
    cacheTokens: int
    cacheRateBps: int | None
    estimatedCostMicroUsd: int
    fallbackCalls: int
    repairCalls: int


class TraceProviderCall(TypedDict):
    jobId: str | None
    provider: str
    model: str
    status: str
    latencyMs: int
    attemptNo: int
    fallbackUsed: bool
    repairUsed: bool
    errorClass: str | None
    inputTokens: int
    outputTokens: int
    cacheTokens: int
    estimatedCostMicroUsd: int


class TraceRow(TypedDict):
    ordinal: int
    confidenceBps: int
    evidenceCount: int
    decision: str | None
    reasons: list[str]
    candidateCount: int
    topScoreBps: int | None
    failedGates: list[str]
    exact: bool


class AiTrace(TypedDict):
    entityType: str
    entityId: str
    requestIds: list[str]
    requestsTruncated: bool
    jobs: list[TraceJob]
    jobsTruncated: bool
    usageVisible: bool
    usage: TraceUsage
    providerCalls: list[TraceProviderCall]
    callsTruncated: bool
    documentStatus: str | None
    documentType: str | None
    pageCount: int | None
    inputBytes: int | None
    currentRunId: str | None
    extractionMethod: str | None
    parserVersion: str | None
    modelVersion: str | None
    confidenceBps: int | None
    retrievalDegraded: bool | None
    rowCount: int | None
    rows: list[TraceRow]
    rowsTruncated: bool
    documentReasons: list[str]


class QuotePricePoint(TypedDict):
    day: str
    priceVnd: str
    documentId: str
    rowId: str


class SupplierTrackRecord(TypedDict):
    receipts: int
    cleanReceipts: int
    priorPrices: list[QuotePricePoint]
    priceDeltaVnd: NotRequired[str]


class ImpactObservation(TypedDict):
    caseId: str
    arm: str
    confirmed: bool
    valid: bool
    reviewSeconds: int
    procurementSeconds: int
    checkingSeconds: int
    correctionSeconds: int
    aiWaitSeconds: int
    elapsedSeconds: int
    rows: int
    autoMatched: int
    reviewed: int
    knownDiscrepancies: int
    detected: int
    falsePositives: int
    rework: int
    hourlyVnd: int
    aiVnd: int
    readySeconds: NotRequired[int]
    leadSeconds: NotRequired[int]


class ImpactReceipt(TypedDict):
    id: str


class ImpactArm(TypedDict):
    arm: str
    reviewSeconds: int
    procurementSeconds: int
    checkingSeconds: int
    correctionSeconds: int
    aiWaitSeconds: int
    elapsedSeconds: int
    rows: int
    autoMatched: int
    reviewed: int
    knownDiscrepancies: int
    detected: int
    falsePositives: int
    rework: int
    attempts: int
    valid: int
    readySeconds: int
    readyCount: int
    leadSeconds: int
    leadCount: int
    aiVnd: int
    laborVnd: int
    activeSeconds: int
    validElapsedSeconds: int
    minActiveSeconds: int
    maxActiveSeconds: int
    missed: int


class ImpactReport(TypedDict):
    documents: int
    readyDocuments: int
    documentSeconds: int
    orders: int
    receivedOrders: int
    orderSeconds: int
    reviews: int
    resolvedReviews: int
    reviewSeconds: int
    rows: int
    autoMatched: int
    reviewed: int
    calls: int
    cases: int
    triplets: int
    estimatedMicroUsd: str
    allArms: list[ImpactArm]
    matchedArms: list[ImpactArm]


class PortalSubmission(TypedDict):
    externalId: str
    supplierCode: str
    filename: str
    declaredType: str
    contentType: str
    contentBase64: str


class PortalDelivery(TypedDict):
    id: str
    version: int
    supplierId: str
    supplierCode: str
    claimedCode: str
    externalId: str
    filename: str
    sha256: str
    status: str
    conflict: str
    reason: str
    createdAt: str


class PortalDecision(TypedDict):
    decision: str
    reason: str


class PortalRecovery(TypedDict):
    reason: str


class PilotRequest(TypedDict):
    simulateFailure: bool
    reason: str


class PilotReceipt(TypedDict):
    id: str
    version: int
    eventId: str
    status: str
    attempts: int
    totalVnd: str
    supplierId: str
    receiptId: str
    invoiceNo: str
    invoiceDate: str
    purchaseOrderId: str
    netVnd: str
    taxVnd: str
    shippingVnd: str
    currency: str


class Client:
    def __init__(self, base: str):
        self.base = base.rstrip("/")

    def listDashboard(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/dashboard"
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

    def listProcurementReport(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/reports/procurement"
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

    def listAIQualityReport(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/reports/ai-quality"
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

    def getProfile(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/me"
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

    def listOrganizations(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/organizations"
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

    def createOrganization(
        self,
        body: NewOrganization,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/organizations"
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

    def selectOrganization(
        self,
        id: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/organizations/{id}/select".replace("{id}", quote(id, safe=""))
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

    def getSettings(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/organization/settings"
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

    def editSettings(
        self,
        body: SettingsInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/organization/settings"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="PATCH",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listMembers(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/members"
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

    def addMember(
        self,
        body: AddMember,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/members"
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

    def editMember(
        self,
        id: str,
        body: EditMember,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/members/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="PATCH",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listWarehouses(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/warehouses"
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

    def createWarehouse(
        self,
        body: WarehouseInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/warehouses"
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

    def editWarehouse(
        self,
        id: str,
        body: WarehouseInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/warehouses/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="PATCH",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listPolicies(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/approval-policies"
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

    def createPolicy(
        self,
        body: PolicyInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/approval-policies"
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

    def activatePolicy(
        self,
        id: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/approval-policies/{id}/activate".replace(
            "{id}", quote(id, safe="")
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

    def listAudit(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/audit-events"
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

    def corelive(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/health/live"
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

    def coreready(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/health/ready"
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

    def listSkus(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/skus"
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

    def createSku(
        self,
        body: SKUInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/skus"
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

    def getSku(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/skus/{id}".replace("{id}", quote(id, safe=""))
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

    def editSku(
        self,
        id: str,
        body: SKUInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/skus/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="PATCH",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listIngredients(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/ingredients"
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

    def createIngredient(
        self,
        body: TaxonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/ingredients"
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

    def listManufacturers(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/manufacturers"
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

    def createManufacturer(
        self,
        body: TaxonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/manufacturers"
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

    def listAliases(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/aliases"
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

    def createAlias(
        self,
        body: AliasInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/aliases"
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

    def listSuppliers(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/suppliers"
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

    def createSupplier(
        self,
        body: SupplierInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/suppliers"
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

    def getSupplier(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/suppliers/{id}".replace("{id}", quote(id, safe=""))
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

    def editSupplier(
        self,
        id: str,
        body: SupplierInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/suppliers/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="PATCH",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listOffers(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/offers"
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

    def createOffer(
        self,
        body: OfferInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/offers"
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

    def getOffer(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/offers/{id}".replace("{id}", quote(id, safe=""))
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

    def editOffer(
        self,
        id: str,
        body: OfferInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/offers/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="PATCH",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listMappings(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/suppliers/{id}/mappings".replace("{id}", quote(id, safe=""))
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

    def createMapping(
        self,
        id: str,
        body: MappingInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/suppliers/{id}/mappings".replace("{id}", quote(id, safe=""))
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

    def listSearch(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/search"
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

    def listRevisions(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/skus/{id}/revisions".replace("{id}", quote(id, safe=""))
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

    def getRevision(
        self,
        id: str,
        revision: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/skus/{id}/revisions/{revision}".replace(
            "{id}", quote(id, safe="")
        ).replace("{revision}", quote(revision, safe=""))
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

    def archiveSku(
        self,
        id: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/skus/{id}/archive".replace("{id}", quote(id, safe=""))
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

    def approveAlias(
        self,
        id: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/aliases/{id}/approve".replace(
            "{id}", quote(id, safe="")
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

    def revokeAlias(
        self,
        id: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/aliases/{id}/revoke".replace("{id}", quote(id, safe=""))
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

    def createImport(
        self,
        body: ImportInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/imports"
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

    def getImport(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/imports/{id}".replace("{id}", quote(id, safe=""))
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

    def createExport(
        self,
        body: ExportInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/exports"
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

    def getExport(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/exports/{id}".replace("{id}", quote(id, safe=""))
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

    def finalizeImport(
        self,
        id: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/imports/{id}/finalize".replace(
            "{id}", quote(id, safe="")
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

    def commitImport(
        self,
        id: str,
        body: ImportCommit,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/imports/{id}/commit".replace("{id}", quote(id, safe=""))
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

    def verifyMapping(
        self,
        id: str,
        mappingId: str,
        body: VerifyMapping,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/suppliers/{id}/mappings/{mappingId}/verify".replace(
            "{id}", quote(id, safe="")
        ).replace("{mappingId}", quote(mappingId, safe=""))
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

    def compareOffers(
        self,
        body: CompareInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/offers/compare"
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

    def createDocumentUploadUrl(
        self,
        body: DocumentUploadUrlInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/documents/upload-url"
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

    def uploadDocumentContent(
        self,
        token: str,
        body: bytes,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/documents/upload/{token}".replace(
            "{token}", quote(token, safe="")
        )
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

    def finalizeDocument(
        self,
        documentId: str,
        body: DocumentFinalizeInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/documents/{documentId}/finalize".replace(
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

    def listDocuments(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/documents"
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

    def getDocument(
        self,
        documentId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/documents/{documentId}".replace(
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
            return json.load(response)

    def getDocumentPreviewUrl(
        self,
        documentId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/documents/{documentId}/preview-url".replace(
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
            return json.load(response)

    def downloadDocumentContent(
        self,
        token: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/documents/download/{token}".replace(
            "{token}", quote(token, safe="")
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

    def cancelDocument(
        self,
        documentId: str,
        body: JobActionInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/documents/{documentId}/cancel".replace(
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

    def retryDocument(
        self,
        documentId: str,
        body: JobActionInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/documents/{documentId}/retry".replace(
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

    def listJobs(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/jobs"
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

    def getJob(
        self,
        jobId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/jobs/{jobId}".replace("{jobId}", quote(jobId, safe=""))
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

    def retryJob(
        self,
        jobId: str,
        body: JobActionInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/jobs/{jobId}/retry".replace("{jobId}", quote(jobId, safe=""))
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

    def cancelJob(
        self,
        jobId: str,
        body: JobActionInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/jobs/{jobId}/cancel".replace("{jobId}", quote(jobId, safe=""))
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

    def streamEvents(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/events"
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

    def getDocumentExtracted(
        self,
        documentId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/documents/{documentId}/extracted".replace(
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
            return json.load(response)

    def getDocumentPageImageUrl(
        self,
        documentId: str,
        pageNo: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/documents/{documentId}/pages/{pageNo}/image-url".replace(
            "{documentId}", quote(documentId, safe="")
        ).replace("{pageNo}", quote(pageNo, safe=""))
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

    def listAiUsage(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/ai/usage"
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

    def getDocumentMatches(
        self,
        documentId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/documents/{documentId}/matches".replace(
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
            return json.load(response)

    def rematchDocument(
        self,
        documentId: str,
        body: RematchInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/documents/{documentId}/rematch".replace(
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

    def getCatalogIndexStatus(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/index/status"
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

    def rebuildCatalogIndex(
        self,
        body: IndexRebuildInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/index/rebuild"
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

    def listReviewTasks(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/review/tasks"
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

    def getReviewTask(
        self,
        taskId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/review/tasks/{taskId}".replace(
            "{taskId}", quote(taskId, safe="")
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
            return json.load(response)

    def claimReviewTask(
        self,
        taskId: str,
        body: ReviewClaimInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/review/tasks/{taskId}/claim".replace(
            "{taskId}", quote(taskId, safe="")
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

    def releaseReviewTask(
        self,
        taskId: str,
        body: ReviewActionReasonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/review/tasks/{taskId}/release".replace(
            "{taskId}", quote(taskId, safe="")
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

    def correctReviewRow(
        self,
        taskId: str,
        body: RowCorrectionInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/review/tasks/{taskId}/correct".replace(
            "{taskId}", quote(taskId, safe="")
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

    def decideReviewTask(
        self,
        taskId: str,
        body: ReviewDecisionInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/review/tasks/{taskId}/decide".replace(
            "{taskId}", quote(taskId, safe="")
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

    def applyDocument(
        self,
        documentId: str,
        body: DocumentApplyInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/documents/{documentId}/apply".replace(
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

    def listPurchaseRequests(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-requests"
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

    def createPurchaseRequest(
        self,
        body: CreatePurchaseRequestInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-requests"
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

    def getPurchaseRequest(
        self,
        requestId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-requests/{requestId}".replace(
            "{requestId}", quote(requestId, safe="")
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
            return json.load(response)

    def previewSourcingPlan(
        self,
        requestId: str,
        body: SourcingPreviewInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-requests/{requestId}/sourcing/preview".replace(
            "{requestId}", quote(requestId, safe="")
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

    def commitSourcingPlan(
        self,
        requestId: str,
        body: CommitSourcingPlanInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-requests/{requestId}/sourcing/commit".replace(
            "{requestId}", quote(requestId, safe="")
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

    def cancelPurchaseRequest(
        self,
        requestId: str,
        body: ProcurementReasonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-requests/{requestId}/cancel".replace(
            "{requestId}", quote(requestId, safe="")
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

    def listPurchaseOrders(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-orders"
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

    def createPurchaseOrder(
        self,
        body: CreatePurchaseOrderInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-orders"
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

    def getPurchaseOrder(
        self,
        poId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-orders/{poId}".replace("{poId}", quote(poId, safe=""))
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

    def updatePurchaseOrder(
        self,
        poId: str,
        body: UpdatePurchaseOrderInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-orders/{poId}".replace("{poId}", quote(poId, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="PATCH",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listPurchaseOrderRevisions(
        self,
        poId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-orders/{poId}/revisions".replace(
            "{poId}", quote(poId, safe="")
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
            return json.load(response)

    def submitPurchaseOrder(
        self,
        poId: str,
        body: SubmitPurchaseOrderInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-orders/{poId}/submit".replace(
            "{poId}", quote(poId, safe="")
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

    def approvePurchaseOrder(
        self,
        poId: str,
        body: ApprovalDecisionInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-orders/{poId}/approve".replace(
            "{poId}", quote(poId, safe="")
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

    def rejectPurchaseOrder(
        self,
        poId: str,
        body: ApprovalDecisionInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-orders/{poId}/reject".replace(
            "{poId}", quote(poId, safe="")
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

    def revisePurchaseOrder(
        self,
        poId: str,
        body: ProcurementReasonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-orders/{poId}/revise".replace(
            "{poId}", quote(poId, safe="")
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

    def dispatchPurchaseOrder(
        self,
        poId: str,
        body: DispatchPurchaseOrderInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-orders/{poId}/dispatch".replace(
            "{poId}", quote(poId, safe="")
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

    def cancelPurchaseOrder(
        self,
        poId: str,
        body: ProcurementReasonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-orders/{poId}/cancel".replace(
            "{poId}", quote(poId, safe="")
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

    def listPendingApprovals(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/approvals"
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

    def listGoodsReceipts(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/goods-receipts"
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

    def createGoodsReceipt(
        self,
        body: CreateGoodsReceiptInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/goods-receipts"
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

    def getGoodsReceipt(
        self,
        receiptId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/goods-receipts/{receiptId}".replace(
            "{receiptId}", quote(receiptId, safe="")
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
            return json.load(response)

    def cancelGoodsReceipt(
        self,
        receiptId: str,
        body: ProcurementReasonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/goods-receipts/{receiptId}/cancel".replace(
            "{receiptId}", quote(receiptId, safe="")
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

    def postGoodsReceipt(
        self,
        receiptId: str,
        body: PostGoodsReceiptInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/goods-receipts/{receiptId}/post".replace(
            "{receiptId}", quote(receiptId, safe="")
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

    def listInventoryStock(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/inventory/stock"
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

    def listInventoryLots(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/inventory/lots"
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

    def listStockMovements(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/inventory/movements"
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

    def updateLotDisposition(
        self,
        lotId: str,
        body: UpdateLotDispositionInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/inventory/lots/{lotId}/disposition".replace(
            "{lotId}", quote(lotId, safe="")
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

    def listInventoryAdjustments(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/inventory/adjustments"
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

    def createInventoryAdjustment(
        self,
        body: CreateInventoryAdjustmentInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/inventory/adjustments"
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

    def approveInventoryAdjustment(
        self,
        adjustmentId: str,
        body: ProcurementReasonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/inventory/adjustments/{adjustmentId}/approve".replace(
            "{adjustmentId}", quote(adjustmentId, safe="")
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

    def rejectInventoryAdjustment(
        self,
        adjustmentId: str,
        body: ProcurementReasonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/inventory/adjustments/{adjustmentId}/reject".replace(
            "{adjustmentId}", quote(adjustmentId, safe="")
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

    def listInventoryReturns(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/inventory/returns"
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

    def createInventoryReturn(
        self,
        body: CreateInventoryReturnInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/inventory/returns"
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

    def approveInventoryReturn(
        self,
        returnId: str,
        body: ProcurementReasonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/inventory/returns/{returnId}/approve".replace(
            "{returnId}", quote(returnId, safe="")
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

    def rejectInventoryReturn(
        self,
        returnId: str,
        body: ProcurementReasonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/inventory/returns/{returnId}/reject".replace(
            "{returnId}", quote(returnId, safe="")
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

    def listSupplierInvoices(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/invoices"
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

    def createSupplierInvoice(
        self,
        body: CreateSupplierInvoiceInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/invoices"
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

    def getSupplierInvoice(
        self,
        invoiceId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/invoices/{invoiceId}".replace(
            "{invoiceId}", quote(invoiceId, safe="")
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
            return json.load(response)

    def reconcileSupplierInvoice(
        self,
        invoiceId: str,
        body: ReconcileInvoiceInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/invoices/{invoiceId}/reconcile".replace(
            "{invoiceId}", quote(invoiceId, safe="")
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

    def resolveInvoiceIssue(
        self,
        invoiceId: str,
        issueId: str,
        body: ResolveInvoiceIssueInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/invoices/{invoiceId}/issues/{issueId}/resolve".replace(
            "{invoiceId}", quote(invoiceId, safe="")
        ).replace("{issueId}", quote(issueId, safe=""))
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

    def acceptSupplierInvoice(
        self,
        invoiceId: str,
        body: ProcurementReasonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/invoices/{invoiceId}/accept".replace(
            "{invoiceId}", quote(invoiceId, safe="")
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

    def rejectSupplierInvoice(
        self,
        invoiceId: str,
        body: ProcurementReasonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/invoices/{invoiceId}/reject".replace(
            "{invoiceId}", quote(invoiceId, safe="")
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

    def closePurchaseOrder(
        self,
        poId: str,
        body: ProcurementReasonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/purchase-orders/{poId}/close".replace(
            "{poId}", quote(poId, safe="")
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

    def listCopilotThreads(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/copilot/threads"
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

    def createCopilotThread(
        self,
        body: CreateCopilotThreadInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/copilot/threads"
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

    def getCopilotThread(
        self,
        threadId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/copilot/threads/{threadId}".replace(
            "{threadId}", quote(threadId, safe="")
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
            return json.load(response)

    def deleteCopilotThread(
        self,
        threadId: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/copilot/threads/{threadId}".replace(
            "{threadId}", quote(threadId, safe="")
        )
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="DELETE",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def startCopilotTurn(
        self,
        threadId: str,
        body: StartCopilotTurnInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/copilot/threads/{threadId}/messages".replace(
            "{threadId}", quote(threadId, safe="")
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

    def streamCopilotTurnEvents(
        self,
        threadId: str,
        turnId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/copilot/threads/{threadId}/turns/{turnId}/events".replace(
            "{threadId}", quote(threadId, safe="")
        ).replace("{turnId}", quote(turnId, safe=""))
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

    def cancelCopilotTurn(
        self,
        threadId: str,
        turnId: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/copilot/threads/{threadId}/turns/{turnId}/cancel".replace(
            "{threadId}", quote(threadId, safe="")
        ).replace("{turnId}", quote(turnId, safe=""))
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

    def getCopilotProposal(
        self,
        proposalId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/copilot/proposals/{proposalId}".replace(
            "{proposalId}", quote(proposalId, safe="")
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
            return json.load(response)

    def confirmCopilotProposal(
        self,
        proposalId: str,
        body: CopilotConfirmationInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/copilot/proposals/{proposalId}/confirm".replace(
            "{proposalId}", quote(proposalId, safe="")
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

    def cancelCopilotProposal(
        self,
        proposalId: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/copilot/proposals/{proposalId}/cancel".replace(
            "{proposalId}", quote(proposalId, safe="")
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

    def listReportExports(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/exports"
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

    def createReportExport(
        self,
        body: ReportExportInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/exports"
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

    def getReportExport(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/exports/{id}".replace("{id}", quote(id, safe=""))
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

    def getReportExportDownload(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/exports/{id}/download-url".replace("{id}", quote(id, safe=""))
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

    def downloadReportExport(
        self,
        token: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/reports/download/{token}".replace(
            "{token}", quote(token, safe="")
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

    def listEvalRuns(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/eval-runs"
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

    def createEvalRun(
        self,
        body: EvalRunInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/eval-runs"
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

    def getEvalRun(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/eval-runs/{id}".replace("{id}", quote(id, safe=""))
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

    def startResearchCopilotTurn(
        self,
        threadId: str,
        body: StartResearchCopilotTurnInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/copilot/threads/{threadId}/research-messages".replace(
            "{threadId}", quote(threadId, safe="")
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

    def getAiTrace(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/ai/trace"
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

    def listImpactReport(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/reports/impact"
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

    def createImpactObservation(
        self,
        body: ImpactObservation,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/reports/impact"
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

    def listPortalDeliveries(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/portal-deliveries"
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

    def submitPortalDelivery(
        self,
        body: PortalSubmission,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/portal-deliveries"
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

    def retryPortalDelivery(
        self,
        documentId: str,
        body: PortalRecovery,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/portal-deliveries/{documentId}/retry".replace(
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

    def listDeliveryReviews(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/delivery-reviews"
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

    def decideDeliveryReview(
        self,
        documentId: str,
        body: PortalDecision,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/delivery-reviews/{documentId}/decide".replace(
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

    def getInvoicePilot(
        self,
        invoiceId: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/invoices/{invoiceId}/pilot".replace(
            "{invoiceId}", quote(invoiceId, safe="")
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
            return json.load(response)

    def runInvoicePilot(
        self,
        invoiceId: str,
        body: PilotRequest,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/invoices/{invoiceId}/pilot".replace(
            "{invoiceId}", quote(invoiceId, safe="")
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
