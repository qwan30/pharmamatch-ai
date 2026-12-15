import type { ReactNode } from "react"
import { useState } from "react"
import Link from "next/link"
import { ArrowLeft } from "lucide-react"
import { useApp } from "@/lib/app"
import type { SKU } from "@/lib/core.generated"
import { Button, Empty, Modal } from "@/components/ui"
import { useSave } from "./api"
import "./catalog.css"

export function Back({ href, children }: { href: string; children: ReactNode }) {
  return (
    <div className="row">
      <Link className="row link small" href={href}>
        <ArrowLeft size={14} />
        {children}
      </Link>
    </div>
  )
}

export function Grid<T>({
  name,
  rows,
  columns,
  identify,
  empty,
}: {
  name: string
  rows: T[]
  columns: [string, (item: T) => ReactNode, ("number" | "text")?][]
  identify: (item: T) => string | number
  empty?: ReactNode
}) {
  const { t } = useApp()
  if (!rows.length) return empty ?? <Empty title={t("No records yet", "Chưa có dữ liệu")} />
  return (
    <div className="table-wrap master-grid" role="region" tabIndex={0} aria-label={name}>
      <table>
        <caption className="sr-only">{name}</caption>
        <thead>
          <tr>
            {columns.map(([header, , kind]) => (
              <th key={header} scope="col" className={kind}>
                {header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((item) => (
            <tr key={identify(item)}>
              {columns.map(([header, render, kind]) => (
                <td key={header} className={kind}>
                  <span className="master-label" aria-hidden="true">
                    {header}
                  </span>
                  <div>{render(item)}</div>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
export function Identity({ sku }: { sku: SKU }) {
  return (
    <>
      <Link className="link" href={"/catalog/" + sku.id}>
        {sku.brand || sku.skuCode}
      </Link>
      <div className="muted small">
        {sku.skuCode} · v{sku.revision}
      </div>
    </>
  )
}
export function Strengths({ sku }: { sku: SKU }) {
  return sku.components?.length
    ? sku.components.map((part, index) => (
        <div key={index}>
          {part.ingredientCode}{" "}
          <strong>
            {part.amount} {part.unit}
          </strong>{" "}
          / {part.denominatorAmount} {part.denominatorUnit}
        </div>
      ))
    : "—"
}
export function Packaging({ sku }: { sku: SKU }) {
  const pack = sku.pack
  return (
    <>
      {pack?.orderUnit || "—"} · {pack?.baseUnitsPerOrderPack || "—"} {pack?.baseUnit}
      <div className="small muted">
        {pack?.levels?.map((level) => level.count + " × " + level.child).join(" · ")}
      </div>
    </>
  )
}
export function Confirm({
  label,
  target,
  path,
  version,
  description,
  danger,
  reason,
}: {
  label: string
  target: string
  path: string
  version?: number
  description: string
  danger?: boolean
  reason?: boolean
}) {
  const { t, notify } = useApp()
  const [open, show] = useState(false)
  const { save, pending, feedback } = useSave()
  return (
    <>
      <Button variant={danger ? "danger" : "outline"} size="sm" onClick={() => show(true)}>
        {label}
      </Button>
      <Modal open={open} title={label} onClose={() => !pending && show(false)}>
        <form
          className="stack"
          onSubmit={async (e) => {
            e.preventDefault()
            const body = reason ? { reason: new FormData(e.currentTarget).get("reason") } : {}
            const result = await save({ path, body, version })
            if (result) {
              show(false)
              notify(t("Changes saved", "Đã lưu thay đổi"))
            }
          }}
        >
          <strong>
            {target}
            {version ? " · v" + version : ""}
          </strong>
          <p>{description}</p>
          {reason && (
            <label className="field">
              {t("Reason", "Lý do")}
              <input required name="reason" maxLength={160} />
            </label>
          )}
          {feedback}
          <div className="actions">
            <Button variant="outline" disabled={pending} onClick={() => show(false)}>
              {t("Cancel", "Hủy")}
            </Button>
            <Button variant={danger ? "destructive" : "primary"} type="submit" disabled={pending}>
              {label}
            </Button>
          </div>
        </form>
      </Modal>
    </>
  )
}
