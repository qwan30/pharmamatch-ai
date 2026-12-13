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
}
