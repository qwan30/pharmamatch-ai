import type { Handler } from "@/lib/model"
import { DomainError } from "@/lib/permissions"
import { requests, orders } from "./procurement"
import { receipts, inventory } from "./receiving"
import { invoices } from "./invoicing"
export { messages as errors } from "./messages"

export const handle: Handler = (w, actor, action, payload) => {
  if (action.startsWith("purchasing.request.")) return requests(w, actor, action, payload)
  if (action.startsWith("purchasing.order.")) return orders(w, actor, action, payload)
  if (action.startsWith("purchasing.receipt.")) return receipts(w, actor, action, payload)
  if (action.startsWith("purchasing.stock.")) return inventory(w, actor, action, payload)
  if (action.startsWith("purchasing.invoice.")) return invoices(w, actor, action, payload)
  throw new DomainError("NOT_FOUND", 404)
}
