"use client"
import { useState } from "react"
import type { PortalDelivery } from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { Results, useDirectory, useSave } from "@/components/catalog/api"
import { Confirm } from "@/components/catalog/shared"
import { Button, PageHeader, Status } from "@/components/ui"

function Delivery({ row, review }: { row: PortalDelivery; review: boolean }) {
  const { t, date, notify } = useApp()
  const { save, feedback, pending } = useSave()
  const conflicts: Record<string, string> = {
    DUPLICATE_ID: t("Delivery ID already used", "Mã giao nhận đã dùng"),
    DUPLICATE_CONTENT: t("Duplicate content", "Nội dung bị trùng"),
    IDENTITY_CONFLICT: t("Supplier mismatch", "Sai nhà cung cấp"),
    AMBIGUOUS: t("Ambiguous supplier", "Có nhiều nhà cung cấp phù hợp"),
    UNKNOWN_CODE: t("Unrecognized supplier code", "Không xác định được mã nhà cung cấp"),
  }
  return (
    <article className="panel stack" style={{ overflowWrap: "anywhere" }}>
      <h3>
        {row.externalId} · {row.filename}
      </h3>
      <div>
        {date(row.createdAt)} ·{" "}
        {row.status === "HELD" ? t("Awaiting review", "Chờ duyệt") : <Status value={row.status} />}
      </div>
      <div>
        {t("Account", "Tài khoản")} {row.supplierCode} · {t("Declared", "Khai báo")} {row.claimedCode || "—"}
      </div>
      <small>
        {t("Document", "Chứng từ")} {row.id} · v{row.version}
      </small>
      <small>SHA-256 {row.sha256}</small>
      {row.conflict && <strong>{conflicts[row.conflict] ?? row.conflict}</strong>}
      {row.reason && <p>{row.reason}</p>}
      {!review && row.status === "FAILED" && (
        <Confirm
          reason
          label={t("Retry scan", "Quét lại")}
          target={row.externalId}
          path={"portal-deliveries/" + row.id + "/retry"}
          version={row.version}
          description={t("Restart processing of the same file.", "Xử lý lại chính tệp này.")}
        />
      )}
      {review && (
        <form
          className="stack"
          onSubmit={async (e) => {
            e.preventDefault()
            const fd = new FormData(e.currentTarget)
            const result = await save({
              path: "delivery-reviews/" + row.id + "/decide",
              version: row.version,
              body: { decision: fd.get("decision"), reason: fd.get("reason") },
            })
            if (result) notify(t("Decision recorded", "Đã ghi nhận quyết định"))
          }}
        >
          <label className="field">
            {t("Decision", "Quyết định")}
            <select name="decision" required defaultValue="">
              <option value="">{t("Choose", "Chọn")}</option>
              <option value="REJECT">{t("Reject delivery", "Từ chối chứng từ")}</option>
              {row.conflict === "IDENTITY_CONFLICT" && (
                <option value="RELEASE">
                  {t("Verify account and scan", "Xác minh tài khoản và quét")} · {row.supplierCode}
                </option>
              )}
            </select>
          </label>
          <label className="field">
            {t("Reason", "Lý do")}
            <input required name="reason" maxLength={240} />
          </label>
          {feedback}
          <Button type="submit" disabled={pending}>
            {t("Confirm decision", "Xác nhận quyết định")}
          </Button>
        </form>
      )}
    </article>
  )
}

export function DeliveryReviews() {
  const { t } = useApp()
  const query = useDirectory<PortalDelivery>("delivery-reviews")
  if (!query.error && !query.data?.length) return null
  return (
    <section className="stack" data-testid="delivery-reviews">
      <h2>{t("Supplier deliveries", "Chứng từ từ nhà cung cấp")}</h2>
      <Results query={query}>
        {query.data?.map((row) => (
          <Delivery key={row.id} row={row} review />
        ))}
      </Results>
    </section>
  )
}

export function SupplierPortal() {
  const { t, notify } = useApp()
  const query = useDirectory<PortalDelivery>("portal-deliveries")
  const { save, pending, feedback } = useSave()
  const [invalid, setInvalid] = useState(false)
  const [reading, setReading] = useState(false)
  return (
    <div className="stack" data-testid="supplier-portal">
      <PageHeader
        title={t("Supplier portal", "Cổng nhà cung cấp")}
        subtitle={t(
          "Local pilot · synthetic documents only",
          "Thử nghiệm nội bộ · chỉ dùng chứng từ giả lập",
        )}
      />
      <form
        className="panel stack"
        onSubmit={async (e) => {
          e.preventDefault()
          const form = e.currentTarget
          const data = new FormData(form)
          const file = data.get("file")
          setInvalid(false)
          if (!(file instanceof File) || file.size < 1 || file.size > 2 * 1024 * 1024) return setInvalid(true)
          setReading(true)
          try {
            const reader = new FileReader()
            const content = await new Promise<string>((resolve, reject) => {
              reader.onload = () => resolve(String(reader.result).split(",")[1])
              reader.onerror = () => reject(reader.error)
              reader.readAsDataURL(file)
            })
            const result = await save<PortalDelivery>({
              path: "portal-deliveries",
              body: {
                externalId: data.get("externalId"),
                supplierCode: data.get("supplierCode"),
                declaredType: data.get("declaredType"),
                filename: file.name,
                contentType: file.type,
                contentBase64: content,
              },
            })
            if (result) {
              form.reset()
              notify(t("Delivery recorded", "Đã ghi nhận chứng từ"))
            }
          } catch {
            setInvalid(true)
          } finally {
            setReading(false)
          }
        }}
      >
        <label className="field">
          {t("Delivery ID", "Mã giao nhận")}
          <input name="externalId" required pattern="[A-Za-z0-9._\-]{1,80}" maxLength={80} />
        </label>
        <label className="field">
          {t("Supplier code on document", "Mã nhà cung cấp trên chứng từ")}
          <input name="supplierCode" maxLength={160} />
        </label>
        <label className="field">
          {t("Document type", "Loại chứng từ")}
          <select name="declaredType">
            <option value="SUPPLIER_QUOTE">{t("Quotation", "Báo giá")}</option>
            <option value="SUPPLIER_INVOICE">{t("Invoice", "Hóa đơn")}</option>
          </select>
        </label>
        <label className="field">
          {t("File", "Tệp")} · PDF, JPEG, PNG ≤ 2 MiB
          <input required type="file" name="file" accept="application/pdf,image/jpeg,image/png" />
        </label>
        {invalid && (
          <p role="alert">{t("Choose a readable file up to 2 MiB.", "Chọn tệp đọc được tối đa 2 MiB.")}</p>
        )}
        {feedback}
        <Button type="submit" disabled={reading || pending}>
          {t("Submit document", "Gửi chứng từ")}
        </Button>
      </form>
      <div className="actions">
        <h2>{t("My deliveries", "Chứng từ đã gửi")}</h2>
        <Button variant="outline" onClick={() => void query.refetch()}>
          {t("Refresh", "Làm mới")}
        </Button>
      </div>
      <Results query={query}>
        {query.data?.length === 0 && <p>{t("No deliveries yet.", "Chưa có chứng từ.")}</p>}
        {query.data
          ?.slice()
          .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
          .map((row) => (
            <Delivery key={row.id} row={row} review={false} />
          ))}
      </Results>
    </div>
  )
}
