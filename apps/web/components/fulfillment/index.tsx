"use client"
import { useApp } from "@/lib/app"
import { Button, Empty } from "@/components/ui"
import { servicePage } from "@/components/nav"
import { ReceiptDetailView, ReceiptsInbox } from "./receiving"
import { InventoryWorkspace } from "./inventory"
import { InvoiceDetailView, InvoicesInbox } from "./invoices"
import "./fulfillment.css"

export default function Fulfillment() {
  const { path, w, actor, t, go } = useApp()
  const [, section = "", id] = path.split("/")
  const routeKey = section === "receiving" ? "receipts" : section

  if (!servicePage(routeKey, w.permissions, actor.roles)) {
    return (
      <Empty title={t("Access restricted", "Không có quyền truy cập")}>
        <Button onClick={() => go("/settings")}>{t("Go to settings", "Về cài đặt")}</Button>
      </Empty>
    )
  }

  if (section === "receipts" || section === "receiving") {
    return id ? <ReceiptDetailView id={id} /> : <ReceiptsInbox />
  }
  if (section === "inventory") {
    return <InventoryWorkspace />
  }
  return id ? <InvoiceDetailView id={id} /> : <InvoicesInbox />
}
