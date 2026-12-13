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
export type Component = {
  ingredientCode: string
  amount: string
  unit: string
  denominatorAmount: string
  denominatorUnit: string
}
export type PackLevel = {
  unit: string
  count: number
  child: string
}
export type Pack = {
  orderUnit: string
  baseUnit: string
  baseUnitsPerOrderPack: number
  levels: Array<PackLevel>
}
export type Identifier = {
  kind: string
  value: string
  verified: boolean
}
export type SKUInput = {
  skuCode: string
  brand: string
  genericName?: string
  familyCode?: string
  manufacturerCode: string
  dosageForm: string
  route: string
  releaseType: string
  provenance: string
  status: string
  components: Array<Component>
  pack: Pack
  identifiers: Array<Identifier>
}
export type SKU = {
  id: string
  version: number
  skuCode: string
  brand: string
  genericName?: string
  familyCode?: string
  manufacturerCode: string
  dosageForm: string
  route: string
  releaseType: string
  provenance: string
  status: string
  components: Array<Component>
  pack: Pack
  identifiers: Array<Identifier>
  revision: number
  revisionId: string
  identitySignature: string
  quality: Array<string>
}
export type TaxonInput = {
  code: string
  name: string
  country?: string
  aliases?: Array<string>
}
export type Taxon = {
  id: string
  version: number
  code: string
  name: string
  country?: string
  aliases?: Array<string>
}
export type AliasInput = {
  skuId: string
  rawAlias: string
  supplierId?: string
}
export type Alias = {
  id: string
  version: number
  skuId: string
  rawAlias: string
  supplierId?: string
  status: string
  proposedBy: string
  verifiedBy: string | null
  identitySignature: string
}
export type ImportRow = {
  rowNumber: number
  code: string
  status: string
  issues: Array<string>
  outcome: string
  skuId?: string
}
export type ImportSummary = {
  valid: number
  warning: number
  invalid: number
  committed: number
  unchanged: number
  excluded: number
  conflict: number
  pending: number
}
export type ImportInput = {
  filename: string
  mappingVersion: string
  contentBase64: string
}
export type ImportCommit = {
  selectedRows: Array<number>
  chunkSize?: number
}
export type CatalogImport = {
  id: string
  version: number
  status: string
  filename: string
  checksum: string
  mappingVersion: string
  rows: Array<ImportRow>
  summary: ImportSummary
}
export type ExportInput = {
  status?: string
  q?: string
}
export type CatalogExport = {
  id: string
  version: number
  status: string
  expiresAt: string
  csv?: string
}
export type SupplierInput = {
  code: string
  name: string
  status: string
  contact?: string
  externalRef?: string
  leadDays: number
  warehouseIds?: Array<string>
  notes?: string
}
export type Supplier = {
  id: string
  version: number
  code: string
  name: string
  status: string
  contact?: string
  externalRef?: string
  leadDays: number
  warehouseIds?: Array<string>
  notes?: string
}
export type MappingInput = {
  supplierSkuCode: string
  skuId: string
  source: string
  skuRevisionId?: string
}
export type Mapping = {
  id: string
  version: number
  supplierSkuCode: string
  skuId: string
  source: string
  skuRevisionId?: string
  status: string
  proposedBy: string
  verifiedBy: string | null
  identitySignature: string
  supplierId?: string
}
export type VerifyMapping = {
  reason: string
}
export type OfferInput = {
  supplierId: string
  skuId: string
  skuRevisionId: string
  supplierSkuCode: string
  orderUnit: string
  baseUnitsPerOrderPack: number
  priceVnd: string
  taxBps: number
  moq: number
  availablePacks?: number | null
  validFrom: string
  validTo: string
  leadDays: number
  source: string
  shippingVnd?: string | null
  discountVnd?: string
  status?: string
}
export type Offer = {
  id: string
  version: number
  supplierId: string
  skuId: string
  skuRevisionId: string
  supplierSkuCode: string
  orderUnit: string
  baseUnitsPerOrderPack: number
  priceVnd: string
  taxBps: number
  moq: number
  availablePacks: number | null
  validFrom: string
  validTo: string
  leadDays: number
  source: string
  shippingVnd: string | null
  discountVnd: string
  status: string
  revisionId: string
  revision: number
  currency?: string
}
export type ExpectedRevision = {
  offerId: string
  revisionId: string
}
export type Allocation = {
  offerId: string
  revisionId: string
  qtyPacks: number
  totalVnd: string | null
}
export type ComparedOffer = {
  offerId: string
  revisionId: string
  supplierId: string
  priceVnd: string
  netVnd: string | null
  taxVnd: string | null
  shippingVnd: string | null
  totalVnd: string | null
  leadDays: number
  validTo: string
  availablePacks: number | null
  requiresConfirmation: boolean
  eligible: boolean
  reason: string
}
export type CompareInput = {
  skuId: string
  qtyPacks: number
  warehouseId: string
  expectedRevisions?: Array<ExpectedRevision>
}
export type Comparison = {
  skuId: string
  qtyPacks: number
  warehouseId: string
  asOf: string
  offers: Array<ComparedOffer>
  allocations: Array<Allocation>
  feasible: boolean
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
  listSkus(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/skus`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createSku(body:SKUInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/skus`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getSku(id:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/skus/${encodeURIComponent(id)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  editSku(id:string, body:SKUInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/skus/${encodeURIComponent(id)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"PATCH",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listIngredients(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/ingredients`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createIngredient(body:TaxonInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/ingredients`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listManufacturers(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/manufacturers`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createManufacturer(body:TaxonInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/manufacturers`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listAliases(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/aliases`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createAlias(body:AliasInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/aliases`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listSuppliers(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/suppliers`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createSupplier(body:SupplierInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/suppliers`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getSupplier(id:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/suppliers/${encodeURIComponent(id)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  editSupplier(id:string, body:SupplierInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/suppliers/${encodeURIComponent(id)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"PATCH",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listOffers(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/offers`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createOffer(body:OfferInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/offers`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getOffer(id:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/offers/${encodeURIComponent(id)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  editOffer(id:string, body:OfferInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/offers/${encodeURIComponent(id)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"PATCH",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listMappings(id:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/suppliers/${encodeURIComponent(id)}/mappings`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createMapping(id:string, body:MappingInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/suppliers/${encodeURIComponent(id)}/mappings`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listSearch(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/search`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  listRevisions(id:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/skus/${encodeURIComponent(id)}/revisions`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  getRevision(id:string, revision:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/skus/${encodeURIComponent(id)}/revisions/${encodeURIComponent(revision)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  archiveSku(id:string, body:Empty, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/skus/${encodeURIComponent(id)}/archive`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  approveAlias(id:string, body:Empty, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/aliases/${encodeURIComponent(id)}/approve`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  revokeAlias(id:string, body:Empty, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/aliases/${encodeURIComponent(id)}/revoke`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  createImport(body:ImportInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/imports`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getImport(id:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/imports/${encodeURIComponent(id)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createExport(body:ExportInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/exports`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getExport(id:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/exports/${encodeURIComponent(id)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  finalizeImport(id:string, body:Empty, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/imports/${encodeURIComponent(id)}/finalize`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  commitImport(id:string, body:ImportCommit, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/imports/${encodeURIComponent(id)}/commit`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  verifyMapping(id:string, mappingId:string, body:VerifyMapping, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/suppliers/${encodeURIComponent(id)}/mappings/${encodeURIComponent(mappingId)}/verify`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  compareOffers(body:CompareInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/offers/compare`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
}
