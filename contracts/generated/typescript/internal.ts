export type Options = {headers?:HeadersInit,query?:URLSearchParams,signal?:AbortSignal}
export type Health = {
  status: string
}
export type Meta = {
  request_id: string
  version: number
  has_more?: boolean
  next_cursor?: string | null
}
export type Problem = {
  type: string
  title: string
  status: number
  code: string
  request_id: string
  current_version?: number
}
export type JobClaimInput = {
  workerId: string
  queue: string
  leaseSeconds?: number
}
export type JobClaimResult = {
  claimed: boolean
  reason: string | null
  jobId: string
  tenantId: string | null
  entityType: string | null
  entityId: string | null
  runId: string | null
  stage: string | null
  queue: string | null
  generation: number
  fenceToken: number
  attemptNo: number
  leaseUntil: string | null
  inputHash: string | null
  traceparent: string | null
  payload: Record<string, unknown>
}
export type JobHeartbeatInput = {
  workerId: string
  fenceToken: number
  leaseSeconds?: number
}
export type JobLease = {
  jobId: string
  fenceToken: number
  leaseOwner: string
  leaseUntil: string
  state: string
}
export type JobArtifactRef = {
  kind: string
  objectKey: string
  sha256: string
  sizeBytes: number
}
export type JobCompleteInput = {
  workerId: string
  fenceToken: number
  inputHash: string
  outputSchemaVersion: number
  resultDigest: string
  artifacts: Array<JobArtifactRef>
  result: Record<string, unknown>
}
export type JobCompletion = {
  jobId: string
  state: string
  fenceToken: number
  attemptNo: number
  completedAt: string
}
export type JobFailInput = {
  workerId: string
  fenceToken: number
  errorCode: string
  errorMessage: string
  retryable: boolean
  retryAfterSeconds?: number | null
  observations?: Array<StageObservation>
}
export type JobFailureRecorded = {
  jobId: string
  state: string
  fenceToken: number
  attemptNo: number
  dueAt: string | null
}
export type DocumentScanResultInput = {
  jobId: string
  workerId: string
  fenceToken: number
  inputHash: string
  verdict: string
  detectedMime: string
  serverSha256: string
  sizeBytes: number
  pageCount: number | null
  reasonCodes: Array<string>
  scannerVersion: string
  retryable: boolean
}
export type DocumentScanRecorded = {
  documentId: string
  documentStatus: string
  jobId: string
  jobState: string
  scanResultId: string
  verdict: string
}
export type EvidenceAnchor = {
  evidenceId: string
  artifactId: string | null
  sourceType: string
  pageNo: number | null
  bboxMilli: Array<number>
  sheetName: string | null
  cellRef: string | null
  spanStart: number | null
  spanEnd: number | null
  rawText: string
  artifactSha256: string
}
export type ExtractionIssue = {
  code: string
  severity: string
  scope: string
  message: string
}
export type ExtractedHeader = {
  documentType: string
  supplierName: string | null
  referenceNo: string | null
  issueDate: string | null
  validUntil: string | null
  currency: string | null
  netTotalVnd: string | null
  taxTotalVnd: string | null
  grossTotalVnd: string | null
  evidenceIds: Array<string>
  provenance: string
  confidenceBps: number
}
export type ExtractedPage = {
  pageNo: number
  routing: string
  widthPx: number | null
  heightPx: number | null
  rotationDeg: number
  artifactKey: string | null
  checksum: string | null
  textQualityBps: number
  previewPath: string | null
}
export type ExtractedRow = {
  id: string | null
  revisionNo: number
  sourceRowKey: string
  ordinal: number
  rawName: string | null
  normalizedName: string | null
  supplierSku: string | null
  barcode: string | null
  brand: string | null
  ingredientsRaw: Array<string>
  strengthRaw: Array<string>
  dosageForm: string | null
  route: string | null
  releaseType: string | null
  manufacturer: string | null
  packRaw: string | null
  lotNumber: string | null
  expiryDate: string | null
  qtyPacks: number | null
  orderUnit: string | null
  unitPriceVnd: string | null
  priceBasis: string | null
  taxBps: number | null
  lineTotalVnd: string | null
  notes: string | null
  provenance: string
  confidenceBps: number
  evidenceIds: Array<string>
  warnings: Array<string>
  issues: Array<string>
  promptInjectionFlags: Array<string>
}
export type AiUsageEvent = {
  id: string
  documentId: string | null
  jobId: string | null
  runId: string | null
  callId: string
  attemptNo: number
  attemptCount: number
  stage: string
  provider: string
  model: string
  promptVersion: string
  status: string
  inputTokens: number
  outputTokens: number
  cacheTokens: number
  latencyMs: number
  estimatedCostMicroUsd: number
  fallbackUsed: boolean
  fallbackReason: string | null
  repairUsed: boolean
  policyVersion: string
  errorCode: string | null
  createdAt: string
}
export type DocumentExtractionResultInput = {
  jobId: string
  runId: string
  workerId: string
  fenceToken: number
  inputHash: string
  extractionMethod: string
  extractionStatus: string
  confidenceBps: number
  parserVersion: string
  modelVersion: string
  promptVersion: string
  header: ExtractedHeader
  pages: Array<ExtractedPage>
  rows: Array<ExtractedRow>
  evidenceAnchors: Array<EvidenceAnchor>
  warnings: Array<string>
  promptInjectionFlags: Array<string>
  issues: Array<ExtractionIssue>
  retryable: boolean
  observations?: Array<StageObservation>
}
export type DocumentExtractionRecorded = {
  documentId: string
  documentStatus: string
  runId: string
  jobId: string
  jobState: string
  rowCount: number
  pageCount: number
}
export type AiBudgetReserveInput = {
  tenantId: string
  jobId: string | null
  callId: string
  provider: string
  model: string
  estimatedTokens: number
  day?: string | null
}
export type AiBudgetReservation = {
  allowed: boolean
  reason: string | null
  day: string
  dailyTokenCap: number
  reservedTokens: number
  remainingTokens: number
  reservationId: string | null
}
export type AiUsageRecordInput = {
  tenantId: string
  documentId: string | null
  jobId: string | null
  runId: string | null
  callId: string
  attemptNo: number
  attemptCount: number
  stage: string
  provider: string
  model: string
  promptVersion: string
  status: string
  inputTokens: number
  outputTokens: number
  cacheTokens: number
  latencyMs: number
  estimatedCostMicroUsd: number
  fallbackUsed: boolean
  fallbackReason: string | null
  policyVersion: string
  repairUsed: boolean
  errorCode: string | null
}
export type DocumentArtifactUploaded = {
  artifactId: string
  documentId: string
  objectKey: string
  artifactName: string
  kind: string
  contentType: string
  sizeBytes: number
  sha256: string
}
export type GateEvaluations = {
  G01: string
  G02: string
  G03: string
  G04: string
  G05: string
  G06: string
  G07: string
  G08: string
  G09: string
  G10: string
  G11: string
}
export type MatchCandidate = {
  skuId: string
  skuRevisionId: string
  skuCode: string
  skuRevisionNo: number
  brand: string
  exactMatch: boolean
  bm25Rank: number | null
  denseRank: number | null
  fuzzyRank: number | null
  rrfScoreBps: number
  rerankerScoreBps: number
  calibratedPBps: number | null
  gates: GateEvaluations
  eligibleForAuto: boolean
  rejectionReasons: Array<string>
}
export type RowMatchResult = {
  rowId: string
  rowRevisionId: string
  sourceRowKey: string
  decision: string
  decisionReason: string
  selectedSkuId: string | null
  selectedSkuRevisionId: string | null
  calibratedPBps: number | null
  usedExactFastPath: boolean
  usedSemanticRetrieval: boolean
  reasonCodes: Array<string>
  candidates: Array<MatchCandidate>
}
export type MatchSummary = {
  totalRows: number
  autoMatchedCount: number
  needsReviewCount: number
  unmatchedCount: number
  rejectedConflictCount: number
  manualMatchedCount: number
  excludedCount: number
  retrievalDegraded: boolean
}
export type DocumentMatchResultInput = {
  jobId: string
  runId: string
  workerId: string
  fenceToken: number
  inputHash: string
  policyVersion: string
  indexGeneration: string | null
  retrievalDegraded: boolean
  modelVersion: string
  rows: Array<RowMatchResult>
  observations?: Array<StageObservation>
}
export type DocumentMatchRecorded = {
  documentId: string
  documentStatus: string
  matchRunId: string
  jobId: string
  jobState: string
  summary: MatchSummary
}
export type CatalogIndexComponent = {
  ingredientCode: string
  ingredientNames?: Array<string>
  amount: string
  unit: string
  denominatorAmount: string
  denominatorUnit: string
}
export type MatchCandidateLookupInput = {
  workerId: string
  fenceToken: number
  rowOffset?: number
  skuIds?: Array<string>
}
export type MatchCandidateLookupRow = {
  rowId: string
  exactSkuId: string | null
  exactConflict: boolean
  fuzzySkuIds: Array<string>
}
export type MatchCandidateLookup = {
  activeGenerationId: string | null
  collectionName: string | null
  rows: Array<MatchCandidateLookupRow>
  items: Array<CatalogIndexSkuItem>
}
export type CatalogIndexSkuItem = {
  skuId: string
  skuRevisionId: string
  skuRevisionNo: number
  skuCode: string
  brand: string
  genericName: string
  dosageForm: string
  route: string
  releaseType: string
  manufacturerCode: string
  packOrderUnit: string
  packBaseUnit: string
  packBaseUnitsPerOrderPack: number
  status: string
  identitySignature: string
  components: Array<CatalogIndexComponent>
  verifiedIdentifiers: Array<string>
  verifiedAliases: Array<string>
}
export type CatalogIndexSnapshot = {
  tenantId: string
  activeSkuCount: number
  archivedSkuCount: number
  checksum: string
  watermarkAt: string
  items: Array<CatalogIndexSkuItem>
}
export type IndexGenerationPromoteInput = {
  tenantId: string
  jobId: string
  workerId: string
  fenceToken: number
  collectionName: string
  expectedActiveCount: number
  indexedCount: number
  checksum: string
  embeddingModel: string
  sparseModel: string
  rerankerModel: string
}
export type IndexGenerationPromoted = {
  generationId: string
  status: string
  activeGeneration: string | null
  preservedPrevious: boolean
  reason: string | null
}
export type CopilotToolInput = {
  arguments: Record<string, unknown>
}
export type CopilotToolSource = {
  label: string
  href: string
  asOf: string
}
export type CopilotToolResult = {
  asOf: string
  data: Record<string, unknown>
  sourceRefs: Array<CopilotToolSource>
  warnings: Array<string>
  truncated: boolean
}
export type EvalResultInput = {
  tenantId: string
  runId: string
  manifest: string
}
export type EvalReceipt = {
  id: string
  version: number
  manifestSha256: string
}
export type AnalysisRequest = {
  warehouseId?: string | null
  weekStartVn?: string | null
  asOf?: string | null
  budgetCapVnd: number
  requestId?: string | null
}
export type AnalysisScope = {
  warehouseId?: string | null
  weekStartVn?: string | null
  requestId?: string | null
  asOf: string
}
export type EvidenceRef = {
  label: string
  href: string
  asOf: string
  revision?: string
  sourceType?: string
}
export type EligibleOffer = {
  offerId: string
  offerRevisionId: string
  supplierId: string
  skuId: string
  skuRevisionId: string
  priceVnd: string
  taxBps: number
  discountVnd: string
  shippingVnd?: string | null
  moq: number
  availablePacks?: number | null
  leadDays: number
  validTo: string
  sourceDocumentId?: string | null
  eligible: boolean
}
export type AnalysisFinding = {
  code: string
  severity: string
  message: string
  sourceRef?: string
}
export type DecisionAllocation = {
  requestLineId: string
  offerId: string
  offerRevisionId: string
  supplierId: string
  skuId: string
  skuRevisionId: string
  skuCode?: string
  qtyPacks: number
  lineTotalVnd: string
}
export type DecisionShortfall = {
  requestLineId: string
  skuId: string
  requestedPacks: number
  allocatedPacks: number
  shortfallPacks: number
  reason?: string
}
export type ExcludedOfferSummary = {
  offerRevisionId: string
  reasons: Array<string>
}
export type ExcludedLotSummary = {
  lotId: string
  reason: string
}
export type DecisionPacket = {
  status: string
  certificate: string
  scope: AnalysisScope
  asOf: string
  budgetCapVnd: number
  totalVnd?: string | null
  remainingBudgetVnd?: string | null
  objectiveNum?: number
  objectiveDen?: number
  isMultiSupplier: boolean
  draftEligible: boolean
  allocations: Array<DecisionAllocation>
  shortfalls?: Array<DecisionShortfall>
  excludedOffers?: Array<ExcludedOfferSummary>
  excludedLots?: Array<ExcludedLotSummary>
  unprocessedDocuments?: Array<string>
  reasons: Array<string>
  permittedScope: Array<string>
  nextSteps: Array<string>
  evidenceRefs: Array<EvidenceRef>
  readCount: number
  permittedCount: number
  truncated: boolean
  inventoryRevision?: string | null
  scopeSnapshotHash?: string | null
}
export type StageObservation = {
  stage: string
  status: string
  durationMs: number
  calls: number
}
export class Client {
  constructor(private base: string) {}
  internalready(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/health/ready`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  claimJob(jobId:string, body:JobClaimInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/jobs/${encodeURIComponent(jobId)}/claim`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  heartbeatJob(jobId:string, body:JobHeartbeatInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/jobs/${encodeURIComponent(jobId)}/heartbeat`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  completeJob(jobId:string, body:JobCompleteInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/jobs/${encodeURIComponent(jobId)}/complete`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  failJob(jobId:string, body:JobFailInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/jobs/${encodeURIComponent(jobId)}/fail`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  recordDocumentScanResult(documentId:string, body:DocumentScanResultInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/documents/${encodeURIComponent(documentId)}/scan-result`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getDocumentQuarantineContent(documentId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/documents/${encodeURIComponent(documentId)}/quarantine-content`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  recordDocumentExtractionResult(documentId:string, body:DocumentExtractionResultInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/documents/${encodeURIComponent(documentId)}/extraction-result`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  reserveAiBudget(body:AiBudgetReserveInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/ai/budget/reserve`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  recordAiUsage(body:AiUsageRecordInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/ai/usage`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  uploadDocumentArtifact(documentId:string, artifactName:string, body:BodyInit, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/documents/${encodeURIComponent(documentId)}/artifacts/${encodeURIComponent(artifactName)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    if(!headers.has("Content-Type")) headers.set("Content-Type","application/octet-stream")
    return fetch(url,{method:"PUT",headers,signal:options.signal,redirect:"error",body})
  }
  recordDocumentMatchResult(documentId:string, body:DocumentMatchResultInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/documents/${encodeURIComponent(documentId)}/match-result`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getCatalogIndexSnapshot(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/catalog/index-snapshot`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  resolveMatchCandidates(jobId:string, body:MatchCandidateLookupInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/jobs/${encodeURIComponent(jobId)}/match-candidates`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  promoteCatalogIndexGeneration(generationId:string, body:IndexGenerationPromoteInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/catalog/index/generations/${encodeURIComponent(generationId)}/promote`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  runCopilotTool(toolName:string, body:CopilotToolInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/copilot/tools/${encodeURIComponent(toolName)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  recordEvalResult(body:EvalResultInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/eval-results`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
}
