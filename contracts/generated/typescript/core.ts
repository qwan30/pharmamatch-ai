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
export type Empty = {
}
export type Selection = {
  id: string
}
export type NewOrganization = {
  name: string
  slug: string
}
export type Organization = {
  id: string
  version: number
  name: string
  slug: string
}
export type Grant = {
  slug: string
  version: number
  id: string
  name: string
  roles: Array<string>
  active: boolean
  permissions: Array<string>
}
export type Profile = {
  actor: Record<string, unknown>
  memberships: Array<Grant>
  activeOrganization: string | null
  permissions: Array<string>
}
export type SettingsInput = {
  name: string
  timezone: string
  language: string
  tokenLimit: number
  concurrency: number
}
export type Settings = {
  id: string
  version: number
  name: string
  timezone: string
  language: string
  tokenLimit: number
  concurrency: number
  currency: "VND"
  demo: boolean
}
export type AddMember = {
  email: string
  roles: Array<string>
}
export type EditMember = {
  roles: Array<string>
  active: boolean
}
export type Member = {
  id: string
  version: number
  userId: string
  roles: Array<string>
  active: boolean
  name: string
}
export type WarehouseInput = {
  code: string
  name: string
  location: string
  active: boolean
}
export type Warehouse = {
  id: string
  version: number
  code: string
  name: string
  location: string
  active: boolean
}
export type PolicyInput = {
  name: string
  threshold: string
  approvers: number
}
export type Policy = {
  id: string
  version: number
  name: string
  threshold: string
  approvers: number
  active: boolean
  enabledAt: string | null
}
export type Audit = {
  id: string
  version: number
  actorId: string
  action: string
  entity: string
  entityId: string
  reason: string
  requestId: string
  traceId: string
  createdAt: string
  diff: Record<string, unknown>
}
export class Client {
  constructor(private base: string) {}
  getProfile(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/me`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  listOrganizations(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/organizations`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createOrganization(body:NewOrganization, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/organizations`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  selectOrganization(id:string, body:Empty, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/organizations/${encodeURIComponent(id)}/select`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getSettings(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/organization/settings`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  editSettings(body:SettingsInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/organization/settings`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"PATCH",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listMembers(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/members`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  addMember(body:AddMember, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/members`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  editMember(id:string, body:EditMember, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/members/${encodeURIComponent(id)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"PATCH",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listWarehouses(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/warehouses`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createWarehouse(body:WarehouseInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/warehouses`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  editWarehouse(id:string, body:WarehouseInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/warehouses/${encodeURIComponent(id)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"PATCH",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listPolicies(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/approval-policies`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createPolicy(body:PolicyInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/approval-policies`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  activatePolicy(id:string, body:Empty, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/approval-policies/${encodeURIComponent(id)}/activate`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listAudit(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/audit-events`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  corelive(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/health/live`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  coreready(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/health/ready`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
}
