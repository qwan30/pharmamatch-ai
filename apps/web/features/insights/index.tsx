"use client"
import { useApp } from "@/lib/app"
import { allowed } from "@/lib/navigation"
import { Empty } from "@/components/ui"
import { Dashboard } from "./dashboard"
import { Reports } from "./reports-panel"
import { Audit, Jobs } from "./operations"
import { Evaluations } from "./evaluations"
import { Copilot } from "./copilot"
import "./insights.css"

export default function Insights() {
  const { path, actor, t } = useApp()
  if (!allowed(actor, path)) return <Empty title={t("Access restricted", "Bạn không có quyền truy cập")} />
  switch (path) {
    case "/dashboard":
      return <Dashboard />
    case "/operations/jobs":
      return <Jobs />
    case "/operations/evaluations":
      return <Evaluations />
    case "/reports":
      return <Reports />
    case "/audit":
      return <Audit />
    default:
      return <Copilot />
  }
}
