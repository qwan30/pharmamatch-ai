import type { components } from "./generated"
export type Role = components["schemas"]["Role"]
export type Member = components["schemas"]["Member"]
export type Warehouse = {
  id: string
  code: string
  name: string
  active: boolean
  location: string
  version: number
}
export type Product = {
  id: string
  name: string
  ingredient: string
  strength: string
  form: string
  manufacturer: string
  pack: string
  units: number
  code: string
  category: string
  version: number
  active: boolean
  history: string[]
  route?: string
  release?: string
  aliases?: {
    value: string
    supplier: string
    proposer: string
    status: "PENDING" | "ACTIVE" | "REVOKED"
    version: number
  }[]
}
export type Supplier = {
  id: string
  name: string
  email: string
  city: string
  active: boolean
  version: number
}
export type Offer = {
  id: string
  sku: string
  supplier: string
  price: number
  moq: number
  days: number
  until: string
  available: number
  version: number
  source?: string
  skuVersion?: number
}
export type CatalogImport = {
  id: string
  filename: string
  rows: { product: Product; error?: string; committed: boolean }[]
}
export type DocRow = {
  critical?: boolean
  id: string
  raw: string
  quantity: number | null
  price: number | null
  status: "AUTO_MATCHED" | "MANUAL_MATCHED" | "NEEDS_REVIEW" | "REJECTED_CONFLICT" | "EXCLUDED" | "UNMATCHED"
  sku?: string
  reason: string
  source: string
  original: string
  version: number
  notes: string[]
  assigned?: string
  lease?: number
  escalated?: boolean
  skuVersion?: number
  observed?: Record<string, string>
  evidence?: Record<string, string>
  corrected?: boolean
}
export type SourceDoc = {
  id: string
  name: string
  supplier: string
  kind: "SUPPLIER_QUOTE" | "PURCHASE_LIST" | "SUPPLIER_INVOICE"
  created: string
  status: "READY" | "NEEDS_REVIEW" | "QUEUED" | "REJECTED" | "FAILED" | "CANCELLED" | "APPLIED"
  rows: DocRow[]
  version: number
  run: number
  hash: string
  confirmed: boolean
  issue?: string
  target?: string
}
export type OrderLine = {
  units?: number
  sku: string
  qty: number
  price: number
  offer: string
  offerVersion: number
  skuVersion: number
}
export type Order = {
  residual?: {
    requestedBy: string
    reason: string
    by?: string
    at?: string
    lines: { sku: string; qty: number }[]
  }
  history?: {
    at: string
    actor: string
    status: string
    version: number
    lines: OrderLine[]
    total: number
    reason?: string
  }[]
  id: string
  title: string
  supplier: string
  warehouse: string
  lines: OrderLine[]
  subtotal: number
  tax: number
  total: number
  status:
    | "DRAFT"
    | "SUBMITTED"
    | "APPROVED"
    | "REJECTED"
    | "DISPATCHED"
    | "PARTIALLY_RECEIVED"
    | "RECEIVED"
    | "CLOSED"
    | "CANCELLED"
  version: number
  created: string
  author: string
  note: string
  submitted?: string
  decidedBy?: string
  decidedAt?: string
  reason?: string
  request?: string
  dispatchRef?: string
  priority: boolean
  steps?: { title: string; by?: string; at?: string }[]
}
export type Demand = {
  needBy?: string
  id: string
  title: string
  warehouse: string
  lines: { sku: string; qty: number }[]
  created: string
  status: "DRAFT" | "OPEN" | "SOURCED" | "CANCELLED"
  version: number
  order?: string
}
export type Receipt = {
  skuVersion?: number
  rejected?: boolean
  releasedBy?: string
  lotId?: string
  inspector?: string
  id: string
  order: string
  sku: string
  qty: number
  warehouse: string
  lot: string
  expiry: string
  condition: "AVAILABLE" | "QUARANTINED"
  status: "DRAFT" | "POSTED" | "CANCELLED"
  note?: string
  created: string
  version: number
}
export type Lot = {
  skuVersion?: number
  id: string
  sku: string
  warehouse: string
  lot: string
  expiry: string
  condition: Receipt["condition"]
  units: number
  version: number
}
export type Movement = {
  id: string
  lotId: string
  delta: number
  reason: string
  created: string
  actor: string
}
export type StockAction = {
  receipt?: string
  lotVersion?: number
  id: string
  lotId: string
  delta: number
  kind: "adjustments" | "returns"
  reason: string
  created: string
  author: string
  status: "SUBMITTED" | "APPROVED"
  version: number
  decidedBy?: string
  decidedAt?: string
}
export type Invoice = {
  credits?: { stock: string; units: number; reason: string; actor: string; time: string; reference: string }[]
  id: string
  number: string
  order: string
  sku: string
  qty: number
  price: number
  total: number
  created: string
  version: number
  status: "DRAFT" | "MATCHED" | "EXCEPTION" | "ACCEPTED" | "REJECTED"
  issue?: string
  reason?: string
  source?: string
}
export type Message = {
  time?: string
  q: string
  answer: string
  tools: string[]
  links: { href: string; label: string }[]
  proposal?: { order: Order; expires: number; status: "PENDING" | "CONFIRMED" | "CANCELLED" }
}
export type Thread = { id: string; owner: string; title: string; messages: Message[] }
export type Audit = { id: string; time: string; actor: string; action: string; target: string; reason: string }
export type Workspace = {
  permissions?: string[]
  invitations?: { member: Member; code: string; expires: number }[]
  preferences?: { locale: "en" | "vi"; tokens: number; concurrency: number }
  id: string
  name: string
  version: number
  members: Member[]
  warehouses: Warehouse[]
  policy: string
  policies?: { name: string; steps: number; active: boolean }[]
  products: Product[]
  suppliers: Supplier[]
  offers: Offer[]
  imports: CatalogImport[]
  documents: SourceDoc[]
  orders: Order[]
  requests: Demand[]
  receipts: Receipt[]
  lots: Lot[]
  movements: Movement[]
  stock: StockAction[]
  invoices: Invoice[]
  evaluations?: import("@/features/insights/evaluation").Evaluation[]
  threads: Thread[]
  audit: Audit[]
}

export type Actor = { qualified?: boolean; id: string; name: string; roles: Role[] }
export type Session = components["schemas"]["Session"]
export type Result = {
  panel?: import("@/server/identity/foundation").PanelData
  invite?: string
  csv?: string
  id?: string
  href?: string
  message?: string
  preview?: Order
}
export type Action = components["schemas"]["Action"]
export type Handler = (w: Workspace, actor: Actor, action: string, payload: unknown) => Result
