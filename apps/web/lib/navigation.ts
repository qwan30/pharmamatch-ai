import type { Actor, Role } from "./model"
import { hasRole } from "./permissions"
export const access: Record<string, Role[]> = {
  dashboard: [],
  documents: ["Buyer", "Reviewer", "Warehouse", "Finance"],
  review: ["Reviewer", "Buyer", "Catalog"],
  "purchase-requests": ["Buyer"],
  approvals: ["Approver"],
  "purchase-orders": ["Approver", "Buyer", "Finance", "Warehouse"],
  receipts: ["Warehouse", "Finance", "Buyer", "Approver"],
  catalog: ["Buyer", "Approver", "Finance", "Catalog", "Warehouse", "Reviewer", "Auditor", "Admin"],
  suppliers: ["Buyer", "Approver", "Finance", "Catalog", "Warehouse", "Reviewer", "Auditor", "Admin"],
  offers: ["Buyer", "Approver", "Finance", "Catalog", "Warehouse", "Reviewer", "Auditor", "Admin"],
  inventory: ["Warehouse", "Buyer", "Finance", "Approver"],
  invoices: ["Finance", "Buyer"],
  reports: ["Auditor", "Admin"],
  copilot: ["Buyer", "Approver", "Finance", "Catalog", "Warehouse", "Reviewer", "Admin"],
  "operations/jobs": ["Admin", "Operator"],
  "operations/evaluations": ["Admin", "Auditor"],
  audit: ["Admin", "Auditor"],
  settings: ["Admin"],
  "select-organization": [],
  showcase: ["Admin"],
}
export function allowed(actor: Actor, path: string) {
  const [, base, second, third] = path.split("/")
  if (base === "documents" && third === "review") return hasRole(actor, ...access.review)
  if (base === "catalog" && (second === "new" || second === "imports"))
    return hasRole(actor, "Admin", "Catalog")
  if (base === "purchase-orders" && second === "new") return hasRole(actor, "Buyer")
  const key = base === "operations" ? base + "/" + second : base
  if (!Object.hasOwn(access, key)) return false
  return !access[key].length || hasRole(actor, ...access[key])
}
