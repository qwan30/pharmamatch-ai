"use client"
import { useState } from "react"
import { useApp } from "@/lib/app"
import { Button, Modal } from "./ui"

export function CreateOrganization() {
  const [open, setOpen] = useState(false)
  const { t, act, pending } = useApp()
  return (
    <>
      <Button variant="outline" onClick={() => setOpen(true)}>
        {t("Create organization", "Tạo tổ chức")}
      </Button>
      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title={t("Create organization", "Tạo tổ chức")}
        description={t(
          "This creates an empty local workspace. You will be its first administrator.",
          "Tạo không gian cục bộ trống. Bạn sẽ là quản trị viên đầu tiên.",
        )}
      >
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault()
            void act("organization.create", Object.fromEntries(new FormData(e.currentTarget)))
          }}
        >
          {[
            ["name", t("Organization name", "Tên tổ chức")],
            ["warehouse", t("First warehouse", "Kho đầu tiên")],
            ["location", t("Location", "Vị trí")],
          ].map(([field, label]) => (
            <label key={field} className="field">
              {label}
              <input required name={field} minLength={2} maxLength={80} />
            </label>
          ))}
          <p className="muted">Asia/Ho_Chi_Minh · VND</p>
          <div className="actions">
            <Button variant="outline" onClick={() => setOpen(false)}>
              {t("Cancel", "Hủy")}
            </Button>
            <Button type="submit" disabled={pending}>
              {t("Create workspace", "Tạo không gian")}
            </Button>
          </div>
        </form>
      </Modal>
    </>
  )
}
