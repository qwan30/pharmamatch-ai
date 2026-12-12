import { seedDocuments } from "@/features/records/seed"
import { totals, today } from "@/features/purchasing/calculations"
import type { Role, Member, Workspace, Order, Product } from "@/lib/model"
import { roles } from "@/lib/labels"

const ago = (minutes: number) => new Date(Date.now() - minutes * 60000).toISOString()
const identities: [string, string, Role[]][] = [
  ["linh", "Linh Nguyễn", Object.keys(roles) as Role[]],
  ["minh", "Minh Trần", ["Buyer"]],
  ["lan", "Lan Phạm", ["Approver"]],
  ["an", "An Võ", ["Admin"]],
  ["hoa", "Hoa Lê", ["Reviewer"]],
  ["nam", "Nam Đỗ", ["Warehouse"]],
  ["mai", "Mai Vũ", ["Finance"]],
  ["hai", "Hải Hồ", ["Catalog"]],
  ["duy", "Duy Đặng", ["Auditor"]],
  ["kim", "Kim Lý", ["Operator"]],
  ["thao", "Thảo Phan", ["Buyer"]],
]
const items: [string, string, string, string, number, string, number][] = [
  ["Pana Example Extra", "Paracetamol + Caffeine", "500 mg + 65 mg", "Tablet", 100, "Lotus Labs", 95000],
  ["Amox Example 500", "Amoxicillin", "500 mg", "Capsule", 100, "Pacific Labs", 120000],
  ["Para Example 650", "Paracetamol", "650 mg", "Tablet", 100, "Lotus Labs", 78000],
  ["Vit Example C", "Ascorbic acid", "500 mg", "Tablet", 30, "Greenhill Labs", 45000],
  ["Amox Example 500", "Amoxicillin", "500 mg", "Capsule", 100, "Delta Labs", 110000],
  ["Lora Example 10", "Loratadine", "10 mg", "Tablet", 30, "Pacific Labs", 65000],
  ["Cal Example D", "Calcium carbonate", "500 mg", "Tablet", 60, "Delta Labs", 159000],
  ["Zinc Example 20", "Zinc", "20 mg", "Tablet", 30, "Greenhill Labs", 46000],
]
export const tenants = [
  { id: "north", name: "Hanoi Pharmacy" },
  { id: "south", name: "Saigon Pharmacy" },
]

export function seed(org: string): Workspace {
  const north = org === "north"
  const offset = north ? 1000 : 2000
  const members: Member[] = identities.map(([id, name, roles]) => ({
    id,
    name,
    roles: [...roles],
    qualified: id === "hoa" || id === "linh",
    active: true,
  }))
  const warehouses = (north ? ["Hanoi Central", "West Lake", "Long Biên"] : ["Saigon Central", "Thủ Đức"]).map(
    (name, i) => ({
      id: "WH-" + (offset + i + 1),
      name,
      code: (north ? "HN" : "SG") + "-0" + (i + 1),
      location: north ? "Hà Nội" : "TP. Hồ Chí Minh",
      version: 1,
      active: true,
    }),
  )
  const suppliers = (
    north ? ["Lotus Pharma", "An Bình Medical", "Delta Healthcare"] : ["Pacific Pharma", "Greenhill Trading"]
  ).map((name, i) => ({
    id: "SUP-" + (offset + i + 1),
    name,
    email: "orders" + i + "@example.invalid",
    city: warehouses[0].location,
    version: 1,
    active: true,
  }))
  const products: Product[] = items.map(([name, ingredient, strength, form, units, manufacturer], i) => ({
    id: "SYN-PM-0" + (north ? 101 + i : 201 + i),
    name,
    ingredient,
    strength,
    form,
    units,
    manufacturer,
    route: "Oral",
    release: "Immediate",
    pack: units + " " + form.toLowerCase() + "s",
    code: "SYN-" + (offset + i + 1),
    category: i === 3 || i >= 6 ? "Supplement" : "Medicine",
    history: [],
    active: true,
    version: 1,
  }))
  const offers = suppliers.flatMap((s, j) =>
    products.map((p, i) => ({
      id: "OFF-" + (offset + 1 + i + j * items.length),
      sku: p.id,
      skuVersion: p.version,
      supplier: s.id,
      price: items[i][6] + j * (i % 2 === 0 ? 3500 : -2200),
      moq: 1 + j,
      days: 2 + j,
      until: today(60 - j * 10),
      available: 500 + i * 15,
      version: 1,
    })),
  )
  const make = (
    n: number,
    title: string,
    minutes: number,
    wh: number,
    s: number,
    author: string,
    quantities: number[][],
    status: Order["status"],
    note: string,
  ): Order => {
    const supplier = suppliers[s].id
    const lines = quantities.map(([i, qty]) => {
      const p = products[i]
      const o = offers.find((x) => x.supplier === supplier && x.sku === p.id)!
      return { sku: p.id, qty, price: o.price, offer: o.id, skuVersion: 1, offerVersion: 1, units: p.units }
    })
    const submitted = ago(minutes)
    const resolved = status !== "SUBMITTED"
    const decidedBy = resolved ? "lan" : undefined
    const decidedAt = resolved ? ago(minutes - 65) : undefined
    const id = "PO-" + (offset + n)
    return {
      id,
      title,
      author,
      warehouse: warehouses[wh].id,
      supplier,
      lines,
      ...totals(lines),
      status,
      note,
      priority: n === 42,
      version: resolved ? 3 : 2,
      created: ago(minutes + 20),
      submitted,
      decidedBy,
      decidedAt,
      dispatchRef: ["RECEIVED", "DISPATCHED"].includes(status) ? "SIM-" + id : undefined,
      reason: status === "REJECTED" ? "Please verify the revised pack sizes." : undefined,
      steps: [
        { title: "Submitted", by: author, at: submitted },
        { title: "Procurement review", by: decidedBy, at: decidedAt },
      ],
    }
  }
  const orders = north
    ? [
        make(
          42,
          "Central pharmacy restock",
          1620,
          0,
          0,
          "minh",
          [
            [0, 125],
            [1, 85],
            [2, 60],
          ],
          "SUBMITTED",
          "Priority replenishment for the next delivery window.",
        ),
        make(
          43,
          "Monthly supplement order",
          375,
          1,
          1,
          "thao",
          [
            [3, 90],
            [6, 36],
          ],
          "SUBMITTED",
          "Consolidated request for West Lake.",
        ),
        make(
          44,
          "Branch inventory top-up",
          85,
          2,
          2,
          "minh",
          [
            [4, 90],
            [5, 85],
          ],
          "SUBMITTED",
          "Replenish items below the branch reserve.",
        ),
        make(
          41,
          "Seasonal replenishment",
          1880,
          0,
          1,
          "minh",
          [[5, 20]],
          "APPROVED",
          "Standard replenishment.",
        ),
        make(40, "Outpatient supplies", 2400, 2, 2, "thao", [[0, 40]], "REJECTED", "Revised quote."),
        make(
          39,
          "Weekly pharmacy delivery",
          2900,
          1,
          1,
          "thao",
          [
            [0, 25],
            [1, 8],
          ],
          "DISPATCHED",
          "Awaiting two delivery lots.",
        ),
        make(38, "Central stock delivery", 4300, 0, 0, "minh", [[0, 20]], "RECEIVED", "Delivery confirmed."),
      ]
    : [make(1, "Saigon opening stock", 120, 0, 0, "thao", [[0, 12]], "SUBMITTED", "First delivery.")]
  const sku = products[0].id,
    warehouse = warehouses[0].id
  const lot = {
    sku,
    skuVersion: 1,
    warehouse,
    lot: "EX-062",
    expiry: today(28),
    condition: "AVAILABLE" as const,
  }
  return {
    id: org,
    name: tenants[north ? 0 : 1].name,
    version: 1,
    members,
    warehouses,
    products,
    suppliers,
    offers,
    orders,
    imports: [],
    stock: [],
    threads: [],
    preferences: { locale: "vi", tokens: 32000, concurrency: 2 },
    policy: "Standard review",
    policies: [{ name: "Standard review", steps: 1, active: true }],
    documents: north ? seedDocuments(products, suppliers) : [],
    requests: north
      ? [
          {
            id: "PR-1001",
            title: "Monthly replenishment",
            warehouse,
            lines: [
              { sku, qty: 20 },
              { sku: products[1].id, qty: 15 },
            ],
            status: "OPEN",
            created: ago(400),
            version: 1,
            needBy: today(14),
          },
        ]
      : [],
    receipts: north
      ? [
          {
            ...lot,
            id: "RCV-1001",
            lotId: "LOT-1001",
            order: "PO-1038",
            qty: 20,
            status: "POSTED",
            inspector: "nam",
            created: ago(3950),
            version: 2,
          },
        ]
      : [],
    lots: north ? [{ ...lot, id: "LOT-1001", units: 2000, version: 1 }] : [],
    movements: north
      ? [
          {
            id: "MOV-1001",
            lotId: "LOT-1001",
            delta: 2000,
            reason: "RCV-1001",
            created: ago(3950),
            actor: "nam",
          },
        ]
      : [],
    invoices: north
      ? [
          {
            id: "INV-1001",
            number: "EX-0001",
            order: "PO-1038",
            sku,
            qty: 20,
            price: 96000,
            total: 2016000,
            status: "EXCEPTION",
            issue: "UNIT_PRICE_VARIANCE",
            version: 2,
            created: ago(300),
          },
        ]
      : [],
    audit: orders.map((o, i) => ({
      id: "EVT-" + (offset + orders.length - i),
      actor: o.decidedBy ?? o.author,
      time: o.decidedAt ?? o.submitted!,
      target: o.id,
      reason: o.reason ?? "",
      action: o.decidedBy ? "approval." + o.status.toLowerCase() : "purchasing.order.submit",
    })),
  }
}
