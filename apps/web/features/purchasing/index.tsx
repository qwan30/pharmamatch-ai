"use client"
import { useApp } from "@/lib/app"
import { Requests } from "./requests"
import { Orders } from "./orders"
import { Receipts } from "./receipts"
import { Inventory } from "./inventory"
import { Invoices } from "./invoices"
import { Missing } from "./common"
import "./purchasing.css"

export default function Purchasing() {
  const { path, w, actor } = useApp()
  const [, area, id, action] = path.split("/")
  return (
    <div className="buy" key={[w.id, actor.id, path].join(":")}>
      {area === "purchase-requests" ? (
        <Requests id={id} sourcing={action === "sourcing"} />
      ) : area === "purchase-orders" ? (
        <Orders id={id} />
      ) : area === "receipts" ? (
        <Receipts id={id} />
      ) : area === "inventory" ? (
        <Inventory page={id} />
      ) : area === "invoices" ? (
        <Invoices id={id} />
      ) : (
        <Missing />
      )}
    </div>
  )
}
