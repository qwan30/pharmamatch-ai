from __future__ import annotations
import json
from typing import TypedDict, NotRequired
from urllib.request import Request, urlopen
from urllib.parse import quote, urlencode


class Health(TypedDict):
    status: str


class Meta(TypedDict):
    request_id: str
    version: int
    has_more: NotRequired[bool]
    next_cursor: NotRequired[str | None]


class Problem(TypedDict):
    type: str
    title: str
    status: int
    code: str
    request_id: str
    current_version: NotRequired[int]


class Empty(TypedDict):
    pass


class Selection(TypedDict):
    id: str


class NewOrganization(TypedDict):
    name: str
    slug: str


class Organization(TypedDict):
    id: str
    version: int
    name: str
    slug: str


class Grant(TypedDict):
    slug: str
    version: int
    id: str
    name: str
    roles: list[str]
    active: bool
    permissions: list[str]


class Profile(TypedDict):
    actor: dict[str, object]
    memberships: list[Grant]
    activeOrganization: str | None
    permissions: list[str]


class SettingsInput(TypedDict):
    name: str
    timezone: str
    language: str
    tokenLimit: int
    concurrency: int


class Settings(TypedDict):
    id: str
    version: int
    name: str
    timezone: str
    language: str
    tokenLimit: int
    concurrency: int
    currency: str
    demo: bool


class AddMember(TypedDict):
    email: str
    roles: list[str]


class EditMember(TypedDict):
    roles: list[str]
    active: bool


class Member(TypedDict):
    id: str
    version: int
    userId: str
    roles: list[str]
    active: bool
    name: str


class WarehouseInput(TypedDict):
    code: str
    name: str
    location: str
    active: bool


class Warehouse(TypedDict):
    id: str
    version: int
    code: str
    name: str
    location: str
    active: bool


class PolicyInput(TypedDict):
    name: str
    threshold: str
    approvers: int


class Policy(TypedDict):
    id: str
    version: int
    name: str
    threshold: str
    approvers: int
    active: bool
    enabledAt: str | None


class Audit(TypedDict):
    id: str
    version: int
    actorId: str
    action: str
    entity: str
    entityId: str
    reason: str
    requestId: str
    traceId: str
    createdAt: str
    diff: dict[str, object]


class Component(TypedDict):
    ingredientCode: str
    amount: str
    unit: str
    denominatorAmount: str
    denominatorUnit: str


class PackLevel(TypedDict):
    unit: str
    count: int
    child: str


class Pack(TypedDict):
    orderUnit: str
    baseUnit: str
    baseUnitsPerOrderPack: int
    levels: list[PackLevel]


class Identifier(TypedDict):
    kind: str
    value: str
    verified: bool


class SKUInput(TypedDict):
    skuCode: str
    brand: str
    genericName: NotRequired[str]
    familyCode: NotRequired[str]
    manufacturerCode: str
    dosageForm: str
    route: str
    releaseType: str
    provenance: str
    status: str
    components: list[Component]
    pack: Pack
    identifiers: list[Identifier]


class SKU(TypedDict):
    id: str
    version: int
    skuCode: str
    brand: str
    genericName: NotRequired[str]
    familyCode: NotRequired[str]
    manufacturerCode: str
    dosageForm: str
    route: str
    releaseType: str
    provenance: str
    status: str
    components: list[Component]
    pack: Pack
    identifiers: list[Identifier]
    revision: int
    revisionId: str
    identitySignature: str
    quality: list[str]


class TaxonInput(TypedDict):
    code: str
    name: str
    country: NotRequired[str]
    aliases: NotRequired[list[str]]


class Taxon(TypedDict):
    id: str
    version: int
    code: str
    name: str
    country: NotRequired[str]
    aliases: NotRequired[list[str]]


class AliasInput(TypedDict):
    skuId: str
    rawAlias: str
    supplierId: NotRequired[str]


class Alias(TypedDict):
    id: str
    version: int
    skuId: str
    rawAlias: str
    supplierId: NotRequired[str]
    status: str
    proposedBy: str
    verifiedBy: str | None
    identitySignature: str


class ImportRow(TypedDict):
    rowNumber: int
    code: str
    status: str
    issues: list[str]
    outcome: str
    skuId: NotRequired[str]


class ImportSummary(TypedDict):
    valid: int
    warning: int
    invalid: int
    committed: int
    unchanged: int
    excluded: int
    conflict: int
    pending: int


class ImportInput(TypedDict):
    filename: str
    mappingVersion: str
    contentBase64: str


class ImportCommit(TypedDict):
    selectedRows: list[int]
    chunkSize: NotRequired[int]


class CatalogImport(TypedDict):
    id: str
    version: int
    status: str
    filename: str
    checksum: str
    mappingVersion: str
    rows: list[ImportRow]
    summary: ImportSummary


class ExportInput(TypedDict):
    status: NotRequired[str]
    q: NotRequired[str]


class CatalogExport(TypedDict):
    id: str
    version: int
    status: str
    expiresAt: str
    csv: NotRequired[str]


class SupplierInput(TypedDict):
    code: str
    name: str
    status: str
    contact: NotRequired[str]
    externalRef: NotRequired[str]
    leadDays: int
    warehouseIds: NotRequired[list[str]]
    notes: NotRequired[str]


class Supplier(TypedDict):
    id: str
    version: int
    code: str
    name: str
    status: str
    contact: NotRequired[str]
    externalRef: NotRequired[str]
    leadDays: int
    warehouseIds: NotRequired[list[str]]
    notes: NotRequired[str]


class MappingInput(TypedDict):
    supplierSkuCode: str
    skuId: str
    source: str
    skuRevisionId: NotRequired[str]


class Mapping(TypedDict):
    id: str
    version: int
    supplierSkuCode: str
    skuId: str
    source: str
    skuRevisionId: NotRequired[str]
    status: str
    proposedBy: str
    verifiedBy: str | None
    identitySignature: str
    supplierId: NotRequired[str]


class VerifyMapping(TypedDict):
    reason: str


class OfferInput(TypedDict):
    supplierId: str
    skuId: str
    skuRevisionId: str
    supplierSkuCode: str
    orderUnit: str
    baseUnitsPerOrderPack: int
    priceVnd: str
    taxBps: int
    moq: int
    availablePacks: NotRequired[int | None]
    validFrom: str
    validTo: str
    leadDays: int
    source: str
    shippingVnd: NotRequired[str | None]
    discountVnd: NotRequired[str]
    status: NotRequired[str]


class Offer(TypedDict):
    id: str
    version: int
    supplierId: str
    skuId: str
    skuRevisionId: str
    supplierSkuCode: str
    orderUnit: str
    baseUnitsPerOrderPack: int
    priceVnd: str
    taxBps: int
    moq: int
    availablePacks: int | None
    validFrom: str
    validTo: str
    leadDays: int
    source: str
    shippingVnd: str | None
    discountVnd: str
    status: str
    revisionId: str
    revision: int
    currency: NotRequired[str]


class ExpectedRevision(TypedDict):
    offerId: str
    revisionId: str


class Allocation(TypedDict):
    offerId: str
    revisionId: str
    qtyPacks: int
    totalVnd: str | None


class ComparedOffer(TypedDict):
    offerId: str
    revisionId: str
    supplierId: str
    priceVnd: str
    netVnd: str | None
    taxVnd: str | None
    shippingVnd: str | None
    totalVnd: str | None
    leadDays: int
    validTo: str
    availablePacks: int | None
    requiresConfirmation: bool
    eligible: bool
    reason: str


class CompareInput(TypedDict):
    skuId: str
    qtyPacks: int
    warehouseId: str
    expectedRevisions: NotRequired[list[ExpectedRevision]]


class Comparison(TypedDict):
    skuId: str
    qtyPacks: int
    warehouseId: str
    asOf: str
    offers: list[ComparedOffer]
    allocations: list[Allocation]
    feasible: bool


class Client:
    def __init__(self, base: str):
        self.base = base.rstrip("/")

    def getProfile(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/me"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listOrganizations(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/organizations"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def createOrganization(
        self,
        body: NewOrganization,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/organizations"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def selectOrganization(
        self,
        id: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/organizations/{id}/select".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def getSettings(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/organization/settings"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def editSettings(
        self,
        body: SettingsInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/organization/settings"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="PATCH",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listMembers(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/members"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def addMember(
        self,
        body: AddMember,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/members"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def editMember(
        self,
        id: str,
        body: EditMember,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/members/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="PATCH",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listWarehouses(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/warehouses"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def createWarehouse(
        self,
        body: WarehouseInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/warehouses"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def editWarehouse(
        self,
        id: str,
        body: WarehouseInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/warehouses/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="PATCH",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listPolicies(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/approval-policies"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def createPolicy(
        self,
        body: PolicyInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/approval-policies"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def activatePolicy(
        self,
        id: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/approval-policies/{id}/activate".replace(
            "{id}", quote(id, safe="")
        )
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listAudit(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/audit-events"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def corelive(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/health/live"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def coreready(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/health/ready"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listSkus(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/skus"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def createSku(
        self,
        body: SKUInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/skus"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def getSku(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/skus/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def editSku(
        self,
        id: str,
        body: SKUInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/skus/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="PATCH",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listIngredients(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/ingredients"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def createIngredient(
        self,
        body: TaxonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/ingredients"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listManufacturers(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/manufacturers"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def createManufacturer(
        self,
        body: TaxonInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/manufacturers"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listAliases(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/aliases"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def createAlias(
        self,
        body: AliasInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/aliases"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listSuppliers(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/suppliers"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def createSupplier(
        self,
        body: SupplierInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/suppliers"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def getSupplier(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/suppliers/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def editSupplier(
        self,
        id: str,
        body: SupplierInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/suppliers/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="PATCH",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listOffers(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/offers"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def createOffer(
        self,
        body: OfferInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/offers"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def getOffer(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/offers/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def editOffer(
        self,
        id: str,
        body: OfferInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/offers/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="PATCH",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listMappings(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/suppliers/{id}/mappings".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def createMapping(
        self,
        id: str,
        body: MappingInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/suppliers/{id}/mappings".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listSearch(
        self,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/search"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def listRevisions(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/skus/{id}/revisions".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def getRevision(
        self,
        id: str,
        revision: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/skus/{id}/revisions/{revision}".replace(
            "{id}", quote(id, safe="")
        ).replace("{revision}", quote(revision, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def archiveSku(
        self,
        id: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/skus/{id}/archive".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def approveAlias(
        self,
        id: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/aliases/{id}/approve".replace(
            "{id}", quote(id, safe="")
        )
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def revokeAlias(
        self,
        id: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/aliases/{id}/revoke".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def createImport(
        self,
        body: ImportInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/imports"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def getImport(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/imports/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def createExport(
        self,
        body: ExportInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/exports"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def getExport(
        self,
        id: str,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/exports/{id}".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = None
        request = Request(
            url,
            method="GET",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def finalizeImport(
        self,
        id: str,
        body: Empty,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/imports/{id}/finalize".replace(
            "{id}", quote(id, safe="")
        )
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def commitImport(
        self,
        id: str,
        body: ImportCommit,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/catalog/imports/{id}/commit".replace("{id}", quote(id, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def verifyMapping(
        self,
        id: str,
        mappingId: str,
        body: VerifyMapping,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/suppliers/{id}/mappings/{mappingId}/verify".replace(
            "{id}", quote(id, safe="")
        ).replace("{mappingId}", quote(mappingId, safe=""))
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def compareOffers(
        self,
        body: CompareInput,
        *,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ):
        path = "/api/v1/offers/compare"
        url = self.base + path + ("?" + urlencode(query) if query else "")
        data = json.dumps(body).encode()
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)
