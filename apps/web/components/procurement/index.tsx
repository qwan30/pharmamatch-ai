"use client"
import Link from "next/link"
import { z } from "zod"
import { useApp } from "@/lib/app"
import { Empty } from "@/components/ui"
import { servicePage } from "@/components/nav"
import { PurchaseRequestDetailView, PurchaseRequestsInbox } from "./purchase-requests"
import { PurchaseOrderDetailView, PurchaseOrdersInbox } from "./purchase-orders"
import { ApprovalsInbox } from "./approvals"
import "../catalog/catalog.css"
import "./procurement.css"

export default function Procurement() {
  const { path, w, actor, t } = useApp()
  const [, area, id, extra] = path.split("/")
  if (!area || !servicePage(area, w.permissions, actor.roles)) {
    return <Empty title={t("Access restricted", "Không có quyền truy cập")} />
  }
  if (!extra) {
    if (area === "purchase-requests") {
      if (!id) return <PurchaseRequestsInbox />
      if (z.uuid().safeParse(id).success) return <PurchaseRequestDetailView id={id} />
    }
    if (area === "purchase-orders") {
      if (!id) return <PurchaseOrdersInbox />
      if (z.uuid().safeParse(id).success) return <PurchaseOrderDetailView id={id} />
    }
    if (area === "approvals" && !id) return <ApprovalsInbox />
  }
  return (
    <Empty title={t("Page not found", "Không tìm thấy trang")}>
      <Link className="link" href={"/" + area}>
        {t("Back", "Quay lại")}
      </Link>
    </Empty>
  )
}
