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
export type JobDispatchInput = {
  eventId: string
  jobId: string
  tenantId: string
  stage: string
  queue: string
  generation: number
  schemaVersion: number
  traceparent: string
}
export type JobDispatchAck = {
  accepted: boolean
  taskId: string
  jobId: string
  queue: string
}
export type ScanRequest = {
  documentId: string
  jobId: string
  workerId: string
  fenceToken: number
  filename: string
  declaredMime: string
  maxBytes: number
}
export type ScanReport = {
  documentId: string
  verdict: string
  detectedMime: string
  serverSha256: string
  sizeBytes: number
  pageCount: number | null
  reasonCodes: Array<string>
  scannerVersion: string
  retryable: boolean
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
  policyVersion: string
  repairUsed: boolean
  errorCode: string | null
  createdAt: string
}
export type ExtractRequest = {
  documentId: string
  jobId: string
  runId: string
  tenantId: string
  workerId: string
  fenceToken: number
  filename: string
  declaredMime: string
  simulateFault?: string | null
}
export type ExtractReport = {
  documentId: string
  runId: string
  documentType: string
  extractionMethod: string
  extractionStatus: string
  confidenceBps: number
  pageCount: number
  rowCount: number
  header: ExtractedHeader
  pages: Array<ExtractedPage>
  rows: Array<ExtractedRow>
  evidenceAnchors: Array<EvidenceAnchor>
  warnings: Array<string>
  promptInjectionFlags: Array<string>
  issues: Array<ExtractionIssue>
  parserVersion: string
  modelVersion: string
  promptVersion: string
  repairAttempts: number
  fallbackUsed: boolean
  budgetExhausted: boolean
  retryable: boolean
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
export type MatchRequest = {
  documentId: string
  jobId: string
  runId: string
  tenantId: string
  workerId: string
  fenceToken: number
  policyVersion: string
  calibratedAutoEnabled: boolean
  simulateQdrantOutage?: boolean
}
export type MatchReport = {
  documentId: string
  runId: string
  policyVersion: string
  indexGeneration: string | null
  retrievalDegraded: boolean
  modelVersion: string
  summary: MatchSummary
  rows: Array<RowMatchResult>
}
export type AiIndexRebuildRequest = {
  tenantId: string
  jobId: string
  generationId: string
  workerId: string
  fenceToken: number
  simulateInterrupt?: boolean
  simulateCountMismatch?: boolean
}
export type AiIndexRebuildReport = {
  tenantId: string
  generationId: string
  collectionName: string
  status: string
  expectedActiveCount: number
  indexedCount: number
  checksum: string
  preservedPrevious: boolean
}
export type RunCopilotTurnInput = {
  turnId: string
  message: string
  locale: string
  toolGrant: string
  allowedTools: Array<string>
  deadline: string
}
export type CopilotPlanResult = {
  outcome: string
  steps: number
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
export type RunResearchCopilotTurnInput = {
  turnId: string
  message: string
  locale: string
  toolGrant: string
  allowedTools: Array<string>
  deadline: string
  architecture: string
  maxModelTurns: number
  analysisRequest?: AnalysisRequest
}
export type ResearchCopilotPlanResult = {
  outcome: string
  architecture: string
  modelTurns: number
  toolCalls: number
  graphSteps: number
  inputTokens: number
  outputTokens: number
  decisionPacket?: DecisionPacket
  findings: Array<AnalysisFinding>
  evidenceRefs: Array<EvidenceRef>
}
export class Client {
  constructor(private base: string) {}
  ailive(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/health/live`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  aiready(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/health/ready`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  dispatchAiJob(body:JobDispatchInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/ai/v1/jobs/dispatch`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  scanDocument(body:ScanRequest, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/ai/v1/scan`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  extractDocument(body:ExtractRequest, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/ai/v1/extract`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  matchDocumentRows(body:MatchRequest, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/ai/v1/match`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  rebuildAiCatalogIndex(body:AiIndexRebuildRequest, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/ai/v1/index/rebuild`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  runCopilotTurn(body:RunCopilotTurnInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/copilot/turn`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  runResearchCopilotTurn(body:RunResearchCopilotTurnInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/internal/v1/copilot/research/turn`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
}
