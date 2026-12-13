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
}
