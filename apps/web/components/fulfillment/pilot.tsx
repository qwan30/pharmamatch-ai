"use client"
import type { PilotReceipt } from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { formatVnd } from "@/lib/design/money"
import { Results, useResource, useSave } from "@/components/catalog/api"
import { Button } from "@/components/ui"

export function InvoicePilot({ id }: { id: string }) {
  const { t, locale } = useApp()
  const path = "invoices/" + id + "/pilot"
  const query = useResource<PilotReceipt>(path)
  const { save, pending, feedback } = useSave()
  const receipt = query.data?.data
  return (
    <section className="panel stack" data-testid="invoice-pilot" style={{ overflowWrap: "anywhere" }}>
      <h2>{t("Local accounting pilot", "Thử nghiệm kế toán nội bộ")}</h2>
      <p>
        {t(
          "Simulated acknowledgment only. No external transfer, posting or payment.",
          "Chỉ mô phỏng xác nhận. Không truyền ra ngoài, ghi sổ hay thanh toán.",
        )}
      </p>
      <Results query={query}>
        {receipt && (
          <>
            <small>{receipt.eventId}</small>
            <div>
              {receipt.invoiceNo} · {receipt.invoiceDate} · {receipt.currency}
            </div>
            <div>
              {t("Net", "Trước thuế")} {formatVnd(receipt.netVnd, locale)} · {t("Tax", "Thuế")}{" "}
              {formatVnd(receipt.taxVnd, locale)} · {t("Freight", "Vận chuyển")}{" "}
              {formatVnd(receipt.shippingVnd, locale)}
            </div>
            {receipt.receiptId && (
              <small>
                {t("Import receipt", "Biên nhận nhập liệu")} {receipt.receiptId}
              </small>
            )}
            <strong>
              {formatVnd(receipt.totalVnd, locale)} · {t("Attempts", "Số lần thử")} {receipt.attempts}
            </strong>
            <div role="status">
              {receipt.status === "ACKNOWLEDGED"
                ? t("Acknowledged locally", "Đã xác nhận nội bộ")
                : receipt.status === "FAILED"
                  ? t("Simulated failure", "Lỗi mô phỏng")
                  : t("Ready", "Sẵn sàng")}
            </div>
            {receipt.status !== "ACKNOWLEDGED" && (
              <form
                key={receipt.attempts}
                className="stack"
                onSubmit={async (e) => {
                  e.preventDefault()
                  const data = new FormData(e.currentTarget)
                  await save({
                    path,
                    version: receipt.version,
                    body: {
                      reason: data.get("reason"),
                      simulateFailure: data.has("simulateFailure"),
                    },
                  })
                }}
              >
                <label className="field">
                  {t("Reason", "Lý do")}
                  <input name="reason" required maxLength={240} />
                </label>
                <label>
                  <input type="checkbox" name="simulateFailure" /> {t("Simulate failure", "Mô phỏng lỗi")}
                </label>
                {feedback}
                <Button disabled={pending} type="submit">
                  {receipt.attempts
                    ? t("Retry locally", "Thử lại nội bộ")
                    : t("Confirm local simulation", "Xác nhận mô phỏng nội bộ")}
                </Button>
              </form>
            )}
          </>
        )}
      </Results>
    </section>
  )
}
