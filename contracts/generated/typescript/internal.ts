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
  repairUsed: boolean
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
}
