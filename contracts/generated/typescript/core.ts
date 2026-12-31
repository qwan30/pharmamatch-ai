export type Options = {headers?:HeadersInit,query?:URLSearchParams,signal?:AbortSignal}
export type DashboardSummary = {
  asOf: string
  openPurchaseOrders: number
  postedReceipts: number
  purchaseOrdersAwaitingApproval: number
  invoiceExceptions: number
  reviewBacklog: number
  documentsReceived: number
  nearExpiryLots: number
}
export type ProcurementReport = {
  asOf: string
  startDate: string
  endDate: string
  orders: number
  openOrders: number
  committedVnd: string
  postedReceipts: number
  receivedPacks: number
  acceptedMerchandiseNetVnd: string
  acceptedInvoices: number
  invoicedVnd: string
  exceptions: number
}
export type AIQualityReport = {
  asOf: string
  startDate: string
  endDate: string
  documents: number
  currentMatchDecisions: number
  autoMatched: number
  humanReview: number
  aiCalls: number
  inputTokens: string
  outputTokens: string
  estimatedCostMicroUsd: string
  p95ProviderLatencyMs: number | null
  mode: "OPERATIONAL"
}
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
export type DocumentUploadUrlInput = {
  filename: string
  contentType: string
  sizeBytes: number
  declaredType: string
  supplierId?: string | null
  clientSha256?: string | null
}
export type CapabilityUpload = {
  method: "PUT"
  url: string
  path: string
  token: string
  expiresAt: string
  expiresInSeconds: number
  maxBytes: number
  requiredHeaders: Record<string, unknown>
}
export type CapabilityDownload = {
  documentId: string
  method: "GET"
  url: string
  path: string
  token: string
  contentType: string
  filename: string
  expiresAt: string
  expiresInSeconds: number
}
export type Document = {
  id: string
  version: number
  filename: string
  declaredType: string
  contentType: string
  detectedMime: string | null
  sizeBytes: number
  sha256: string | null
  status: string
  supplierId: string | null
  duplicateOfId: string | null
  uploadedBy: string
  pageCount: number | null
  rejectionReason: string | null
  createdAt: string
  updatedAt: string
}
export type DocumentUploadInit = {
  document: Document
  upload: CapabilityUpload
}
export type DocumentUploadReceipt = {
  documentId: string
  objectKey: string
  sizeBytes: number
  sha256: string
  contentType: string
  uploadedAt: string
}
export type DocumentFinalizeInput = {
  sha256?: string | null
  allowDuplicate?: boolean
}
export type DocumentPage = {
  id: string
  documentId: string
  pageNo: number
  widthPx: number | null
  heightPx: number | null
  checksum: string | null
  artifactKey: string | null
  createdAt: string
}
export type FileScanResult = {
  id: string
  documentId: string
  jobId: string
  verdict: string
  detectedMime: string
  serverSha256: string
  sizeBytes: number
  pageCount: number | null
  reasonCodes: Array<string>
  scannerVersion: string
  createdAt: string
}
export type Job = {
  id: string
  version: number
  entityType: string
  entityId: string
  runId: string
  stage: string
  chunkId: string
  queue: string
  state: string
  generation: number
  fenceToken: number
  attemptCount: number
  maxAttempts: number
  leaseOwner: string | null
  leaseUntil: string | null
  dueAt: string
  lastDispatchedAt: string | null
  inputHash: string
  lastErrorCode: string | null
  lastErrorMessage: string | null
  traceId: string
  requestedBy: string
  createdAt: string
  updatedAt: string
}
export type JobAttempt = {
  id: string
  jobId: string
  attemptNo: number
  fenceToken: number
  workerId: string
  outcome: string
  errorCode: string | null
  errorMessage: string | null
  startedAt: string
  finishedAt: string | null
}
export type DocumentFinalizeResult = {
  document: Document
  job: Job
  duplicateOfId: string | null
}
export type DocumentDetail = {
  document: Document
  pages: Array<DocumentPage>
  scanResults: Array<FileScanResult>
  jobs: Array<Job>
}
export type JobDetail = {
  job: Job
  attempts: Array<JobAttempt>
}
export type JobActionInput = {
  reason: string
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
export type DocumentRun = {
  id: string
  documentId: string
  runNo: number
  status: string
  extractionMethod: string
  parserVersion: string
  modelVersion: string
  promptVersion: string
  isCurrent: boolean
  createdAt: string
  completedAt: string | null
}
export type ExtractionSummary = {
  extractionMethod: string
  extractionStatus: string
  confidenceBps: number
  pageCount: number
  rowCount: number
  blockingIssueCount: number
  warningCount: number
  warnings: Array<string>
  promptInjectionFlags: Array<string>
  issues: Array<ExtractionIssue>
}
export type DocumentExtracted = {
  document: Document
  runs: Array<DocumentRun>
  headers: Array<ExtractedHeader>
  pages: Array<ExtractedPage>
  extractedRows: Array<ExtractedRow>
  evidenceAnchors: Array<EvidenceAnchor>
  extractionSummary: ExtractionSummary
}
export type AiUsageSummary = {
  day: string
  dailyTokenCap: number
  usedInputTokens: number
  usedOutputTokens: number
  reservedTokens: number
  remainingTokens: number
  totalCalls: number
  estimatedCostMicroUsd: number
  events: Array<AiUsageEvent>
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
export type RematchInput = {
  reason: string
}
export type IndexRebuildInput = {
  reason: string
}
export type DocumentMatches = {
  documentId: string
  runId: string | null
  policyVersion: string
  indexGeneration: string | null
  calibratedAutoEnabled: boolean
  summary: MatchSummary
  rows: Array<RowMatchResult>
}
export type CatalogIndexStatus = {
  activeGenerationId: string | null
  activeGeneration: string | null
  collectionName: string | null
  status: string
  indexedSkuCount: number
  activeSkuCount: number
  lagCount: number
  stale: boolean
  lastPromotedAt: string | null
  embeddingModel: string
  sparseModel: string
  rerankerModel: string
}
export type ReviewTask = {
  id: string
  version: number
  documentId: string
  documentFilename: string
  rowId: string
  rowRevisionId: string
  sourceRowKey: string
  status: string
  priority: number
  reasonCodes: Array<string>
  claimedBy: string | null
  claimedByName: string | null
  leaseUntil: string | null
  selectedSkuId: string | null
  selectedSkuRevisionId: string | null
  exclusionCode: string | null
  resolutionReason: string | null
  resolvedBy: string | null
  resolvedAt: string | null
  createdAt: string
  updatedAt: string
}
export type ReviewAction = {
  id: string
  taskId: string
  actorId: string
  actionType: string
  rowRevisionId: string | null
  selectedSkuId: string | null
  reason: string
  metadata: Record<string, unknown>
  createdAt: string
}
export type ReviewTaskDetail = {
  task: ReviewTask
  document: Document
  row: ExtractedRow
  revisions: Array<ExtractedRow>
  evidenceAnchors: Array<EvidenceAnchor>
  matchCandidates: Array<MatchCandidate>
  actions: Array<ReviewAction>
}
export type ReviewClaimInput = {
  leaseMinutes?: number
}
export type ReviewActionReasonInput = {
  reason: string
}
export type RowCorrectionInput = {
  rawName?: string | null
  normalizedName?: string | null
  supplierSku?: string | null
  barcode?: string | null
  brand?: string | null
  ingredientsRaw?: Array<string>
  strengthRaw?: Array<string>
  dosageForm?: string | null
  route?: string | null
  releaseType?: string | null
  manufacturer?: string | null
  packRaw?: string | null
  qtyPacks?: number | null
  orderUnit?: string | null
  unitPriceVnd?: string | null
  priceBasis?: string | null
  taxBps?: number | null
  evidenceIds?: Array<string>
  reason: string
  triggerRematch: boolean
}
export type RowCorrectionResult = {
  task: ReviewTask
  row: ExtractedRow
  rematchJobId: string | null
}
export type ReviewDecisionInput = {
  decision: string
  skuId?: string | null
  exclusionCode?: string | null
  reason: string
}
export type ReviewDecisionResult = {
  task: ReviewTask
  documentStatus: string
  decision: string
  selectedSkuId: string | null
  selectedSkuRevisionId: string | null
  failedGates: Array<string>
}
export type DocumentApplyInput = {
  reason: string
  validFrom?: string | null
  validTo?: string | null
  leadDays?: number | null
  shippingVnd?: string | null
  quoteDate?: string | null
  warehouseId?: string | null
  needByDate?: string | null
  poId?: string | null
  invoiceNo?: string | null
  invoiceDate?: string | null
  missingTaxBps?: number
}
export type DocumentApplyResult = {
  documentId: string
  documentStatus: string
  declaredType: string
  appliedRowCount: number
  excludedRowCount: number
  createdOfferIds: Array<string>
  updatedOfferIds: Array<string>
  alreadyApplied: boolean
  createdPurchaseRequestId?: string | null
  createdInvoiceId?: string | null
}
export type ProcurementReasonInput = {
  reason: string
}
export type PurchaseRequestLineInput = {
  skuId: string
  requestedPacks: number
  needByDate?: string | null
  notes?: string | null
}
export type CreatePurchaseRequestInput = {
  warehouseId: string
  title: string
  needByDate?: string | null
  notes?: string | null
  sourceDocumentId?: string | null
  lines: Array<PurchaseRequestLineInput>
}
export type PurchaseRequestLine = {
  id: string
  requestId: string
  lineNo: number
  skuId: string
  skuRevisionId: string
  skuCode: string
  skuName: string
  orderUnit: string
  baseUnitsPerOrderPack: number
  requestedPacks: number
  allocatedPacks: number
  remainingPacks: number
  needByDate: string | null
  sourceDocumentId: string | null
  sourceRowId: string | null
  notes: string | null
}
export type PurchaseRequest = {
  id: string
  requestNo: string
  version: number
  warehouseId: string
  warehouseName: string
  title: string
  status: string
  needByDate: string | null
  sourceDocumentId: string | null
  notes: string | null
  lineCount: number
  totalRequestedPacks: number
  totalAllocatedPacks: number
  createdBy: string
  createdAt: string
  updatedAt: string
}
export type SourcingCandidateOffer = {
  offerId: string
  offerRevisionId: string
  supplierId: string
  supplierCode: string
  supplierName: string
  skuId: string
  skuRevisionId: string
  orderUnit: string
  baseUnitsPerOrderPack: number
  priceVndPerOrderPack: string
  taxBps: number
  discountVnd: string
  shippingVnd: string
  moq: number
  availableQtySnapshot: number | null
  leadDays: number
  validFrom: string
  validTo: string
  eligible: boolean
  ineligibilityReasons: Array<string>
  availabilityUnknown: boolean
  sourceDocumentId?: string
  sourceRowId?: string
  shippingUnknown?: boolean
  taxUnknown?: boolean
  trackRecord?: SupplierTrackRecord
}
export type SourcingAllocationItem = {
  requestLineId: string
  skuId: string
  offerId: string
  offerRevisionId: string
  supplierId: string
  supplierName: string
  allocatedPacks: number
  priceVndPerOrderPack: string
  taxBps: number
  lineSubtotalVnd: string
  lineTaxVnd: string
  lineTotalVnd: string
  leadDays: number
  discountVnd?: string
  shippingVnd?: string
  landedTotalVnd?: string
}
export type SourcingPreviewLine = {
  requestLineId: string
  skuId: string
  skuCode: string
  skuName: string
  requestedPacks: number
  remainingPacks: number
  candidates: Array<SourcingCandidateOffer>
  proposedAllocations: Array<SourcingAllocationItem>
  unallocatedPacks: number
  warnings: Array<string>
  availableBaseUnits?: string
  baseUnitsPerOrderPack?: number
  orderUnit?: string
  otherOpenRequests?: number
  openOrderedPacks?: string
  expiringBaseUnits?: string
}
export type SourcingPreviewAllocationOverride = {
  requestLineId: string
  offerId: string
  offerRevisionId: string
  allocatedPacks: number
}
export type SourcingPreviewInput = {
  strategy: string
  asOfDate?: string | null
  allocations?: Array<SourcingPreviewAllocationOverride>
  budgetVnd?: string
}
export type SourcingPlanPreview = {
  requestId: string
  strategy: string
  asOfDate: string
  lines: Array<SourcingPreviewLine>
  subtotalVnd: string
  discountVnd: string
  netTotalVnd: string
  taxVnd: string
  shippingVnd: string
  totalVnd: string
  supplierCount: number
  warnings: Array<string>
  budgetVnd?: string
  recommendationHash?: string
  remainingBudgetVnd?: string
  requestVersion?: number
  fastestTotalVnd?: string
  savingsVnd?: string
}
export type CommitSourcingAllocationInput = {
  requestLineId: string
  offerId: string
  offerRevisionId: string
  allocatedPacks: number
}
export type CommitSourcingPlanInput = {
  strategy: string
  notes?: string | null
  allocations: Array<CommitSourcingAllocationInput>
  budgetVnd?: string
  recommendationHash?: string
}
export type SourcingPlanSummary = {
  id: string
  requestId: string
  strategy: string
  status: string
  totalVnd: string
  allocationCount: number
  createdBy: string
  createdAt: string
  budgetVnd?: string
  recommendationHash?: string
}
export type PurchaseOrderLineInput = {
  skuId: string
  offerId?: string | null
  offerRevisionId?: string | null
  sourceRequestLineId?: string | null
  qtyPacks: number
  unitPriceVnd: string
  taxBps: number
  discountVnd?: string
  notes?: string | null
}
export type CreatePurchaseOrderInput = {
  supplierId: string
  warehouseId: string
  sourceRequestId?: string | null
  shippingVnd?: string
  notes?: string | null
  lines: Array<PurchaseOrderLineInput>
}
export type UpdatePurchaseOrderInput = {
  warehouseId?: string | null
  shippingVnd?: string | null
  notes?: string | null
  lines?: Array<PurchaseOrderLineInput>
}
export type PurchaseOrderLine = {
  id: string
  purchaseOrderId: string
  revisionId: string
  lineNo: number
  skuId: string
  skuRevisionId: string
  skuCode: string
  skuName: string
  offerId: string | null
  offerRevisionId: string | null
  sourceRequestLineId: string | null
  orderUnit: string
  baseUnitsPerOrderPack: number
  qtyPacks: number
  baseUnits: number
  unitPriceVnd: string
  taxBps: number
  discountVnd: string
  lineSubtotalVnd: string
  lineNetVnd: string
  lineTaxVnd: string
  lineTotalVnd: string
  notes: string | null
}
export type PurchaseOrderRevision = {
  id: string
  purchaseOrderId: string
  revisionNo: number
  snapshotHash: string
  formulaVersion: string
  currency: "VND"
  subtotalVnd: string
  discountVnd: string
  netTotalVnd: string
  taxVnd: string
  shippingVnd: string
  totalVnd: string
  requiredApprovals: number
  approvalPolicyId: string | null
  createdBy: string
  createdAt: string
}
export type PurchaseOrderApprovalStep = {
  id: string
  purchaseOrderId: string
  revisionId: string
  stepNo: number
  requiredRole: string
  status: string
  approverId: string | null
  approverName: string | null
  reason: string | null
  decidedAt: string | null
}
export type DispatchAttempt = {
  id: string
  purchaseOrderId: string
  revisionId: string
  simulationKey: string
  status: string
  externalRef: string | null
  payloadDigest: string
  errorCode: string | null
  simulation: boolean
  attemptedBy: string
  createdAt: string
  updatedAt: string
}
export type PurchaseOrder = {
  id: string
  poNo: string
  version: number
  revisionNo: number
  currentRevisionId: string
  snapshotHash: string
  supplierId: string
  supplierCode: string
  supplierName: string
  warehouseId: string
  warehouseName: string
  sourceRequestId: string | null
  status: string
  currency: "VND"
  subtotalVnd: string
  discountVnd: string
  netTotalVnd: string
  taxVnd: string
  shippingVnd: string
  totalVnd: string
  requiredApprovals: number
  completedApprovals: number
  externalRef: string | null
  simulationBanner: string
  createdBy: string
  lastEditedBy: string
  submittedBy: string | null
  submittedAt: string | null
  approvedAt: string | null
  dispatchedAt: string | null
  notes: string | null
  createdAt: string
  updatedAt: string
}
export type PurchaseOrderDetail = {
  purchaseOrder: PurchaseOrder
  currentRevision: PurchaseOrderRevision
  lines: Array<PurchaseOrderLine>
  approvalSteps: Array<PurchaseOrderApprovalStep>
  dispatchAttempts: Array<DispatchAttempt>
  simulationBanner: string
}
export type PurchaseRequestDetail = {
  purchaseRequest: PurchaseRequest
  lines: Array<PurchaseRequestLine>
  sourcingPlans: Array<SourcingPlanSummary>
  purchaseOrders: Array<PurchaseOrder>
}
export type SourcingCommitResult = {
  plan: SourcingPlanSummary
  purchaseRequest: PurchaseRequest
  purchaseOrders: Array<PurchaseOrder>
  alreadyCommitted: boolean
}
export type SubmitPurchaseOrderInput = {
  notes?: string | null
}
export type ApprovalDecisionInput = {
  snapshotHash: string
  reason: string
}
export type DispatchPurchaseOrderInput = {
  reason: string
  simulateTimeout?: boolean
}
export type DispatchPurchaseOrderResult = {
  purchaseOrder: PurchaseOrder
  attempt: DispatchAttempt
  reconciled: boolean
  simulationBanner: string
}
export type ApprovalQueueItem = {
  stepId: string
  purchaseOrderId: string
  poNo: string
  poVersion: number
  revisionId: string
  revisionNo: number
  snapshotHash: string
  supplierName: string
  warehouseName: string
  totalVnd: string
  stepNo: number
  requiredApprovals: number
  completedApprovals: number
  requiredRole: string
  status: string
  submittedBy: string | null
  submittedAt: string | null
  canApprove: boolean
  blockReason: string | null
}
export type GoodsReceiptLineInput = {
  poLineId: string
  receivedPacks: number
  lotNumber: string
  expiryDate: string
  disposition: string
  inspectionNote?: string | null
}
export type CreateGoodsReceiptInput = {
  purchaseOrderId: string
  warehouseId: string
  deliveryNoteRef?: string | null
  notes?: string | null
  lines: Array<GoodsReceiptLineInput>
}
export type PostGoodsReceiptInput = {
  reason?: string | null
}
export type GoodsReceiptLine = {
  id: string
  receiptId: string
  poLineId: string
  lineNo: number
  skuId: string
  skuRevisionId: string
  skuCode: string
  skuName: string
  orderUnit: string
  baseUnitsPerOrderPack: number
  receivedPacks: number
  baseUnits: number
  lotId: string | null
  lotNumber: string
  expiryDate: string
  disposition: string
  inspectionNote: string | null
}
export type GoodsReceipt = {
  id: string
  receiptNo: string
  version: number
  purchaseOrderId: string
  poNo: string
  supplierId: string
  warehouseId: string
  warehouseName: string
  status: string
  deliveryNoteRef: string | null
  notes: string | null
  totalReceivedPacks: number
  acceptedBaseUnits: number
  quarantinedBaseUnits: number
  rejectedBaseUnits: number
  createdBy: string
  postedBy: string | null
  postedAt: string | null
  createdAt: string
  updatedAt: string
}
export type GoodsReceiptDetail = {
  receipt: GoodsReceipt
  lines: Array<GoodsReceiptLine>
  poStatus: string
}
export type InventoryStockBalance = {
  warehouseId: string
  warehouseName: string
  skuId: string
  skuCode: string
  skuName: string
  baseUnit: string
  physicalBaseUnits: number
  availableBaseUnits: number
  quarantinedBaseUnits: number
  expiredBaseUnits: number
  damagedBaseUnits: number
  lotCount: number
  earliestExpiryDate: string | null
}
export type InventoryLot = {
  id: string
  version: number
  warehouseId: string
  warehouseName: string
  skuId: string
  skuCode: string
  skuName: string
  lotNumber: string
  expiryDate: string
  disposition: string
  physicalBaseUnits: number
  availableBaseUnits: number
  isExpired: boolean
  sourceReceiptId: string | null
  createdAt: string
  updatedAt: string
}
export type StockMovement = {
  id: string
  warehouseId: string
  lotId: string
  skuId: string
  movementType: string
  deltaBaseUnits: number
  balanceAfterBaseUnits: number
  sourceType: string
  sourceId: string
  reason: string | null
  actorId: string
  createdAt: string
}
export type UpdateLotDispositionInput = {
  disposition: string
  reason: string
}
export type CreateInventoryAdjustmentInput = {
  warehouseId: string
  lotId: string
  adjustmentType: string
  deltaBaseUnits: number
  reason: string
}
export type InventoryAdjustment = {
  id: string
  version: number
  warehouseId: string
  lotId: string
  skuId: string
  lotNumber: string
  adjustmentType: string
  deltaBaseUnits: number
  status: string
  reason: string
  requestedBy: string
  decidedBy: string | null
  decisionReason: string | null
  decidedAt: string | null
  createdAt: string
  updatedAt: string
}
export type CreateInventoryReturnInput = {
  purchaseOrderId: string
  receiptId: string
  warehouseId: string
  lotId: string
  returnBaseUnits: number
  reason: string
}
export type InventoryReturn = {
  id: string
  version: number
  returnNo: string
  purchaseOrderId: string
  receiptId: string
  warehouseId: string
  lotId: string
  skuId: string
  returnBaseUnits: number
  status: string
  reason: string
  requestedBy: string
  decidedBy: string | null
  decisionReason: string | null
  decidedAt: string | null
  createdAt: string
  updatedAt: string
}
export type SupplierInvoiceLineInput = {
  skuId: string
  poLineId?: string | null
  billedPacks: number
  unitPriceVnd: string
  taxBps: number
  discountVnd?: string
  notes?: string | null
}
export type CreateSupplierInvoiceInput = {
  supplierId: string
  purchaseOrderId?: string | null
  sourceDocumentId?: string | null
  invoiceNo: string
  invoiceDate: string
  shippingVnd?: string
  notes?: string | null
  lines: Array<SupplierInvoiceLineInput>
}
export type SupplierInvoiceLine = {
  id: string
  invoiceId: string
  lineNo: number
  skuId: string
  skuCode: string
  skuName: string
  poLineId: string | null
  billedPacks: number
  unitPriceVnd: string
  taxBps: number
  discountVnd: string
  lineSubtotalVnd: string
  lineNetVnd: string
  lineTaxVnd: string
  lineTotalVnd: string
  notes: string | null
}
export type InvoiceAllocation = {
  id: string
  invoiceLineId: string
  poLineId: string
  receiptLineId: string
  allocatedPacks: number
}
export type ReconciliationIssue = {
  id: string
  invoiceId: string
  invoiceLineId: string | null
  issueCode: string
  severity: string
  waivable: boolean
  status: string
  expectedValue: string | null
  actualValue: string | null
  detail: string
  resolvedBy: string | null
  resolutionReason: string | null
  resolvedAt: string | null
}
export type SupplierInvoice = {
  id: string
  version: number
  invoiceNo: string
  normalizedInvoiceNo: string
  supplierId: string
  supplierName: string
  purchaseOrderId: string | null
  sourceDocumentId: string | null
  invoiceDate: string
  status: string
  currency: "VND"
  subtotalVnd: string
  discountVnd: string
  netTotalVnd: string
  taxVnd: string
  shippingVnd: string
  totalVnd: string
  blockingIssueCount: number
  paymentInitiated: boolean
  createdBy: string
  acceptedBy: string | null
  acceptedAt: string | null
  notes: string | null
  createdAt: string
  updatedAt: string
}
export type SupplierInvoiceDetail = {
  invoice: SupplierInvoice
  lines: Array<SupplierInvoiceLine>
  allocations: Array<InvoiceAllocation>
  issues: Array<ReconciliationIssue>
}
export type ReconcileInvoiceInput = {
  purchaseOrderId?: string | null
}
export type ResolveInvoiceIssueInput = {
  action: string
  reason: string
}
export type PurchaseOrderCloseResult = {
  purchaseOrder: PurchaseOrder
  receivedPacks: number
  acceptedInvoiceCount: number
  blockingReasons: Array<string>
}
export type CreateCopilotThreadInput = {
  title: string
}
export type StartCopilotTurnInput = {
  message: string
  locale: string
}
export type CopilotConfirmationInput = {
  confirm: true
}
export type CopilotThread = {
  id: string
  title: string
  version: number
  createdAt: string
  updatedAt: string
}
export type CopilotSource = {
  label: string
  href: string
  asOf: string
}
export type CopilotTurnEvent = {
  id: number
  type: string
  at: string
  text?: string
  toolName?: string
  sources?: Array<CopilotSource>
  proposalId?: string
  result?: Record<string, unknown>
  decisionPacket?: DecisionPacket
}
export type CopilotTurn = {
  id: string
  threadId: string
  message: string
  locale: string
  state: string
  version: number
  events: Array<CopilotTurnEvent>
  createdAt: string
}
export type CopilotThreadDetail = {
  thread: CopilotThread
  turns: Array<CopilotTurn>
}
export type CopilotDraftLine = {
  sourceRequestLineId?: string
  skuId: string
  skuRevisionId: string
  offerRevisionId: string
  skuCode: string
  qtyPacks: number
  netUnitPriceVnd: string
  discountVnd: string
  lineTaxVnd: string
  lineTotalVnd: string
}
export type CopilotDraftPreview = {
  sourceRequestId?: string
  sourceRequestVersion?: number
  supplierName?: string
  warehouseName?: string
  supplierId: string
  warehouseId: string
  lines: Array<CopilotDraftLine>
  subtotalVnd: string
  taxVnd: string
  totalVnd: string
  currency: "VND"
  statusAfterConfirmation: "DRAFT"
  discountVnd: string
  netTotalVnd: string
  shippingVnd: string
  weekStartVn?: string
  budgetCapVnd?: string
  scopeSnapshotHash?: string
  inventoryRevision?: string
}
export type CopilotProposal = {
  id: string
  threadId: string
  version: number
  state: string
  actionType: "CREATE_PO_DRAFT"
  expiresAt: string
  preview: CopilotDraftPreview
  requiresExplicitConfirmation: true
  purchaseOrderId?: string
}
export type ReportExportInput = {
  format: string
  startDate?: string
  endDate?: string
  warehouseId?: string
  supplierId?: string
  status?: string
}
export type ReportExport = {
  id: string
  jobId: string
  version: number
  state: string
  filters: ReportExportInput
  createdAt: string
  expiresAt: string
  downloadToken?: string
}
export type EvalRunInput = {
  datasetSha256: string
  configSha256: string
  commitSha: string
  manifestSha256: string
}
export type EvalRun = {
  id: string
  version: number
  state: string
  createdAt: string
  datasetSha256: string
  configSha256: string
  commitSha: string
  manifestSha256: string
  recordedAt?: string
  manifest?: Record<string, unknown>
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
  requestId?: string
  usableBaseUnits?: string
}
export type DecisionShortfall = {
  requestLineId: string
  skuId: string
  requestedPacks: number
  allocatedPacks: number
  shortfallPacks: number
  reason?: string
  requestId?: string
  usableBaseUnits?: string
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
export type StartResearchCopilotTurnInput = {
  message: string
  locale: string
  architecture: string
  maxModelTurns?: number
  analysisRequest?: AnalysisRequest
  goal?: string
}
export type TraceStage = {
  stage: string
  status: string
  durationMs: number
  calls: number
}
export type TraceAttempt = {
  attemptNo: number
  generation: number | null
  outcome: string
  startedAt: string
  finishedAt: string | null
  durationMs: number | null
  queueWaitMs: number | null
  errorClass: string | null
  errorCode: string | null
  observations: Array<TraceStage>
}
export type TraceJob = {
  id: string
  stage: string
  state: string
  runId: string
  traceId: string | null
  generation: number
  createdAt: string
  attempts: Array<TraceAttempt>
  attemptsTruncated: boolean
}
export type TraceUsage = {
  calls: number
  inputTokens: number
  outputTokens: number
  cacheTokens: number
  cacheRateBps: number | null
  estimatedCostMicroUsd: number
  fallbackCalls: number
  repairCalls: number
}
export type TraceProviderCall = {
  jobId: string | null
  provider: string
  model: string
  status: string
  latencyMs: number
  attemptNo: number
  fallbackUsed: boolean
  repairUsed: boolean
  errorClass: string | null
  inputTokens: number
  outputTokens: number
  cacheTokens: number
  estimatedCostMicroUsd: number
}
export type TraceRow = {
  ordinal: number
  confidenceBps: number
  evidenceCount: number
  decision: string | null
  reasons: Array<string>
  candidateCount: number
  topScoreBps: number | null
  failedGates: Array<string>
  exact: boolean
}
export type AiTrace = {
  entityType: string
  entityId: string
  requestIds: Array<string>
  requestsTruncated: boolean
  jobs: Array<TraceJob>
  jobsTruncated: boolean
  usageVisible: boolean
  usage: TraceUsage
  providerCalls: Array<TraceProviderCall>
  callsTruncated: boolean
  documentStatus: string | null
  documentType: string | null
  pageCount: number | null
  inputBytes: number | null
  currentRunId: string | null
  extractionMethod: string | null
  parserVersion: string | null
  modelVersion: string | null
  confidenceBps: number | null
  retrievalDegraded: boolean | null
  rowCount: number | null
  rows: Array<TraceRow>
  rowsTruncated: boolean
  documentReasons: Array<string>
}
export type QuotePricePoint = {
  day: string
  priceVnd: string
  documentId: string
  rowId: string
}
export type SupplierTrackRecord = {
  receipts: number
  cleanReceipts: number
  priorPrices: Array<QuotePricePoint>
  priceDeltaVnd?: string
}
export type ImpactObservation = {
  caseId: string
  arm: string
  confirmed: boolean
  valid: boolean
  reviewSeconds: number
  procurementSeconds: number
  checkingSeconds: number
  correctionSeconds: number
  aiWaitSeconds: number
  elapsedSeconds: number
  rows: number
  autoMatched: number
  reviewed: number
  knownDiscrepancies: number
  detected: number
  falsePositives: number
  rework: number
  hourlyVnd: number
  aiVnd: number
  readySeconds?: number
  leadSeconds?: number
}
export type ImpactReceipt = {
  id: string
}
export type ImpactArm = {
  arm: string
  reviewSeconds: number
  procurementSeconds: number
  checkingSeconds: number
  correctionSeconds: number
  aiWaitSeconds: number
  elapsedSeconds: number
  rows: number
  autoMatched: number
  reviewed: number
  knownDiscrepancies: number
  detected: number
  falsePositives: number
  rework: number
  attempts: number
  valid: number
  readySeconds: number
  readyCount: number
  leadSeconds: number
  leadCount: number
  aiVnd: number
  laborVnd: number
  activeSeconds: number
  validElapsedSeconds: number
  minActiveSeconds: number
  maxActiveSeconds: number
  missed: number
}
export type ImpactReport = {
  documents: number
  readyDocuments: number
  documentSeconds: number
  orders: number
  receivedOrders: number
  orderSeconds: number
  reviews: number
  resolvedReviews: number
  reviewSeconds: number
  rows: number
  autoMatched: number
  reviewed: number
  calls: number
  cases: number
  triplets: number
  estimatedMicroUsd: string
  allArms: Array<ImpactArm>
  matchedArms: Array<ImpactArm>
}
export type PortalSubmission = {
  externalId: string
  supplierCode: string
  filename: string
  declaredType: string
  contentType: string
  contentBase64: string
}
export type PortalDelivery = {
  id: string
  version: number
  supplierId: string
  supplierCode: string
  claimedCode: string
  externalId: string
  filename: string
  sha256: string
  status: string
  conflict: string
  reason: string
  createdAt: string
}
export type PortalDecision = {
  decision: string
  reason: string
}
export type PortalRecovery = {
  reason: string
}
export type PilotRequest = {
  simulateFailure: boolean
  reason: string
}
export type PilotReceipt = {
  id: string
  version: number
  eventId: string
  status: string
  attempts: number
  totalVnd: string
  supplierId: string
  receiptId: string
  invoiceNo: string
  invoiceDate: string
  purchaseOrderId: string
  netVnd: string
  taxVnd: string
  shippingVnd: string
  currency: string
}
export class Client {
  constructor(private base: string) {}
  listDashboard(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/dashboard`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  listProcurementReport(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/reports/procurement`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  listAIQualityReport(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/reports/ai-quality`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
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
  createDocumentUploadUrl(body:DocumentUploadUrlInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/documents/upload-url`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  uploadDocumentContent(token:string, body:BodyInit, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/documents/upload/${encodeURIComponent(token)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    if(!headers.has("Content-Type")) headers.set("Content-Type","application/octet-stream")
    return fetch(url,{method:"PUT",headers,signal:options.signal,redirect:"error",body})
  }
  finalizeDocument(documentId:string, body:DocumentFinalizeInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/documents/${encodeURIComponent(documentId)}/finalize`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listDocuments(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/documents`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  getDocument(documentId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/documents/${encodeURIComponent(documentId)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  getDocumentPreviewUrl(documentId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/documents/${encodeURIComponent(documentId)}/preview-url`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  downloadDocumentContent(token:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/documents/download/${encodeURIComponent(token)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  cancelDocument(documentId:string, body:JobActionInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/documents/${encodeURIComponent(documentId)}/cancel`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  retryDocument(documentId:string, body:JobActionInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/documents/${encodeURIComponent(documentId)}/retry`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listJobs(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/jobs`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  getJob(jobId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/jobs/${encodeURIComponent(jobId)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  retryJob(jobId:string, body:JobActionInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/jobs/${encodeURIComponent(jobId)}/retry`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  cancelJob(jobId:string, body:JobActionInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/jobs/${encodeURIComponent(jobId)}/cancel`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  streamEvents(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/events`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  getDocumentExtracted(documentId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/documents/${encodeURIComponent(documentId)}/extracted`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  getDocumentPageImageUrl(documentId:string, pageNo:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/documents/${encodeURIComponent(documentId)}/pages/${encodeURIComponent(pageNo)}/image-url`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  listAiUsage(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/ai/usage`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  getDocumentMatches(documentId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/documents/${encodeURIComponent(documentId)}/matches`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  rematchDocument(documentId:string, body:RematchInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/documents/${encodeURIComponent(documentId)}/rematch`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getCatalogIndexStatus(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/index/status`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  rebuildCatalogIndex(body:IndexRebuildInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/catalog/index/rebuild`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listReviewTasks(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/review/tasks`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  getReviewTask(taskId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/review/tasks/${encodeURIComponent(taskId)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  claimReviewTask(taskId:string, body:ReviewClaimInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/review/tasks/${encodeURIComponent(taskId)}/claim`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  releaseReviewTask(taskId:string, body:ReviewActionReasonInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/review/tasks/${encodeURIComponent(taskId)}/release`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  correctReviewRow(taskId:string, body:RowCorrectionInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/review/tasks/${encodeURIComponent(taskId)}/correct`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  decideReviewTask(taskId:string, body:ReviewDecisionInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/review/tasks/${encodeURIComponent(taskId)}/decide`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  applyDocument(documentId:string, body:DocumentApplyInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/documents/${encodeURIComponent(documentId)}/apply`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listPurchaseRequests(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-requests`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createPurchaseRequest(body:CreatePurchaseRequestInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-requests`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getPurchaseRequest(requestId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-requests/${encodeURIComponent(requestId)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  previewSourcingPlan(requestId:string, body:SourcingPreviewInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-requests/${encodeURIComponent(requestId)}/sourcing/preview`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  commitSourcingPlan(requestId:string, body:CommitSourcingPlanInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-requests/${encodeURIComponent(requestId)}/sourcing/commit`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  cancelPurchaseRequest(requestId:string, body:ProcurementReasonInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-requests/${encodeURIComponent(requestId)}/cancel`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listPurchaseOrders(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-orders`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createPurchaseOrder(body:CreatePurchaseOrderInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-orders`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getPurchaseOrder(poId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-orders/${encodeURIComponent(poId)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  updatePurchaseOrder(poId:string, body:UpdatePurchaseOrderInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-orders/${encodeURIComponent(poId)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"PATCH",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listPurchaseOrderRevisions(poId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-orders/${encodeURIComponent(poId)}/revisions`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  submitPurchaseOrder(poId:string, body:SubmitPurchaseOrderInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-orders/${encodeURIComponent(poId)}/submit`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  approvePurchaseOrder(poId:string, body:ApprovalDecisionInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-orders/${encodeURIComponent(poId)}/approve`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  rejectPurchaseOrder(poId:string, body:ApprovalDecisionInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-orders/${encodeURIComponent(poId)}/reject`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  revisePurchaseOrder(poId:string, body:ProcurementReasonInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-orders/${encodeURIComponent(poId)}/revise`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  dispatchPurchaseOrder(poId:string, body:DispatchPurchaseOrderInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-orders/${encodeURIComponent(poId)}/dispatch`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  cancelPurchaseOrder(poId:string, body:ProcurementReasonInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-orders/${encodeURIComponent(poId)}/cancel`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listPendingApprovals(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/approvals`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  listGoodsReceipts(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/goods-receipts`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createGoodsReceipt(body:CreateGoodsReceiptInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/goods-receipts`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getGoodsReceipt(receiptId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/goods-receipts/${encodeURIComponent(receiptId)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  cancelGoodsReceipt(receiptId:string, body:ProcurementReasonInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/goods-receipts/${encodeURIComponent(receiptId)}/cancel`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  postGoodsReceipt(receiptId:string, body:PostGoodsReceiptInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/goods-receipts/${encodeURIComponent(receiptId)}/post`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listInventoryStock(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/inventory/stock`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  listInventoryLots(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/inventory/lots`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  listStockMovements(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/inventory/movements`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  updateLotDisposition(lotId:string, body:UpdateLotDispositionInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/inventory/lots/${encodeURIComponent(lotId)}/disposition`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listInventoryAdjustments(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/inventory/adjustments`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createInventoryAdjustment(body:CreateInventoryAdjustmentInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/inventory/adjustments`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  approveInventoryAdjustment(adjustmentId:string, body:ProcurementReasonInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/inventory/adjustments/${encodeURIComponent(adjustmentId)}/approve`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  rejectInventoryAdjustment(adjustmentId:string, body:ProcurementReasonInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/inventory/adjustments/${encodeURIComponent(adjustmentId)}/reject`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listInventoryReturns(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/inventory/returns`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createInventoryReturn(body:CreateInventoryReturnInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/inventory/returns`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  approveInventoryReturn(returnId:string, body:ProcurementReasonInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/inventory/returns/${encodeURIComponent(returnId)}/approve`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  rejectInventoryReturn(returnId:string, body:ProcurementReasonInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/inventory/returns/${encodeURIComponent(returnId)}/reject`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listSupplierInvoices(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/invoices`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createSupplierInvoice(body:CreateSupplierInvoiceInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/invoices`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getSupplierInvoice(invoiceId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/invoices/${encodeURIComponent(invoiceId)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  reconcileSupplierInvoice(invoiceId:string, body:ReconcileInvoiceInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/invoices/${encodeURIComponent(invoiceId)}/reconcile`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  resolveInvoiceIssue(invoiceId:string, issueId:string, body:ResolveInvoiceIssueInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/invoices/${encodeURIComponent(invoiceId)}/issues/${encodeURIComponent(issueId)}/resolve`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  acceptSupplierInvoice(invoiceId:string, body:ProcurementReasonInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/invoices/${encodeURIComponent(invoiceId)}/accept`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  rejectSupplierInvoice(invoiceId:string, body:ProcurementReasonInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/invoices/${encodeURIComponent(invoiceId)}/reject`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  closePurchaseOrder(poId:string, body:ProcurementReasonInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/purchase-orders/${encodeURIComponent(poId)}/close`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listCopilotThreads(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/copilot/threads`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createCopilotThread(body:CreateCopilotThreadInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/copilot/threads`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getCopilotThread(threadId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/copilot/threads/${encodeURIComponent(threadId)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  deleteCopilotThread(threadId:string, body:Empty, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/copilot/threads/${encodeURIComponent(threadId)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"DELETE",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  startCopilotTurn(threadId:string, body:StartCopilotTurnInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/copilot/threads/${encodeURIComponent(threadId)}/messages`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  streamCopilotTurnEvents(threadId:string, turnId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/copilot/threads/${encodeURIComponent(threadId)}/turns/${encodeURIComponent(turnId)}/events`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  cancelCopilotTurn(threadId:string, turnId:string, body:Empty, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/copilot/threads/${encodeURIComponent(threadId)}/turns/${encodeURIComponent(turnId)}/cancel`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getCopilotProposal(proposalId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/copilot/proposals/${encodeURIComponent(proposalId)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  confirmCopilotProposal(proposalId:string, body:CopilotConfirmationInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/copilot/proposals/${encodeURIComponent(proposalId)}/confirm`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  cancelCopilotProposal(proposalId:string, body:Empty, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/copilot/proposals/${encodeURIComponent(proposalId)}/cancel`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listReportExports(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/exports`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createReportExport(body:ReportExportInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/exports`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getReportExport(id:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/exports/${encodeURIComponent(id)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  getReportExportDownload(id:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/exports/${encodeURIComponent(id)}/download-url`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  downloadReportExport(token:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/reports/download/${encodeURIComponent(token)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  listEvalRuns(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/eval-runs`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createEvalRun(body:EvalRunInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/eval-runs`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getEvalRun(id:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/eval-runs/${encodeURIComponent(id)}`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  startResearchCopilotTurn(threadId:string, body:StartResearchCopilotTurnInput, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/copilot/threads/${encodeURIComponent(threadId)}/research-messages`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getAiTrace(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/ai/trace`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  listImpactReport(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/reports/impact`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  createImpactObservation(body:ImpactObservation, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/reports/impact`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listPortalDeliveries(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/portal-deliveries`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  submitPortalDelivery(body:PortalSubmission, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/portal-deliveries`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  retryPortalDelivery(documentId:string, body:PortalRecovery, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/portal-deliveries/${encodeURIComponent(documentId)}/retry`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  listDeliveryReviews(options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/delivery-reviews`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  decideDeliveryReview(documentId:string, body:PortalDecision, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/delivery-reviews/${encodeURIComponent(documentId)}/decide`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
  getInvoicePilot(invoiceId:string, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/invoices/${encodeURIComponent(invoiceId)}/pilot`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    return fetch(url,{method:"GET",headers,signal:options.signal,redirect:"error"})
  }
  runInvoicePilot(invoiceId:string, body:PilotRequest, options:Options={}) {
    const url=new URL(this.base.replace(/\/$/,"")+`/api/v1/invoices/${encodeURIComponent(invoiceId)}/pilot`)
    if(options.query) url.search=options.query.toString()
    const headers=new Headers(options.headers)
    headers.set("Content-Type","application/json")
    return fetch(url,{method:"POST",headers,signal:options.signal,redirect:"error",body:JSON.stringify(body)})
  }
}
