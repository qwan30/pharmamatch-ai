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
}
