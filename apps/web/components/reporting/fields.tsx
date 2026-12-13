"use client"

import { Feedback, useDirectory } from "@/components/catalog/api"
import { useApp } from "@/lib/app"
import type { ReportExportInput, Supplier, Warehouse } from "@/lib/core.generated"
import { statuses } from "@/lib/labels"

const orderStatuses = [
  "DRAFT", "SUBMITTED", "APPROVED", "REJECTED", "DISPATCH_PENDING", "DISPATCHED",
  "PARTIALLY_RECEIVED", "RECEIVED", "CLOSED", "CANCELLED",
] as const satisfies readonly NonNullable<ReportExportInput["status"]>[]

export function orderStatus(value: string) {
  return orderStatuses.find((status) => status === value)
}

export function OrderFields({ initial = {} }: { initial?: Record<string, string> }) {
  const { t } = useApp()
  const warehouses = useDirectory<Warehouse>("warehouses")
  const suppliers = useDirectory<Supplier>("suppliers")
  return (
    <>
      <label className="field">
        {t("Warehouse", "Kho")}
        <select name="warehouseId" defaultValue={initial.warehouseId} key={warehouses.data ? "ready" : "initial"}>
          <option value="">{t("All warehouses", "Tất cả kho")}</option>
          {!warehouses.data && initial.warehouseId && <option value={initial.warehouseId}>{initial.warehouseId}</option>}
          {warehouses.data?.map((value) => <option key={value.id} value={value.id}>{value.name}</option>)}
        </select>
      </label>
      <label className="field">
        {t("Supplier", "Nhà cung cấp")}
        <select name="supplierId" defaultValue={initial.supplierId} key={suppliers.data ? "ready" : "initial"}>
          <option value="">{t("All suppliers", "Tất cả nhà cung cấp")}</option>
          {!suppliers.data && initial.supplierId && <option value={initial.supplierId}>{initial.supplierId}</option>}
          {suppliers.data?.map((value) => <option key={value.id} value={value.id}>{value.name}</option>)}
        </select>
      </label>
      <label className="field">
        {t("Order status", "Trạng thái đơn hàng")}
        <select name="status" defaultValue={orderStatus(initial.status)}>
          <option value="">{t("All statuses", "Tất cả trạng thái")}</option>
          {orderStatuses.map((value) => <option key={value} value={value}>{value === "DISPATCH_PENDING" ? t("Dispatch pending", "Chờ gửi") : t(statuses[value][0], statuses[value][1])}</option>)}
        </select>
      </label>
      {warehouses.error && <Feedback error={warehouses.error} retry={() => void warehouses.refetch()} />}
      {suppliers.error && <Feedback error={suppliers.error} retry={() => void suppliers.refetch()} />}
    </>
  )
}
