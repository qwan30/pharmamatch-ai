"use client"
import { useState } from "react"
import { formatVnd } from "@/lib/design/money"
import { useApp } from "@/lib/app"
import type { Role } from "@/lib/model"
import type { PanelData } from "@/server/identity/foundation"
import { roles } from "@/lib/labels"
import { Button, Modal, PageHeader, Status, Tabs } from "@/components/ui"
import Settings from "./index"

type MemberRecord = {
  id: string
  userId: string
  name: string
  roles: Role[]
  version: number
  active: boolean
}
type Editor = { kind: "member"; member?: MemberRecord } | { kind: "policy" } | { kind: "organization" }
export function Foundation() {
  const { w, t, actor, act, notify, pending, date, locale } = useApp()
  const [tab, show] = useState("warehouse")
  const [panel, set] = useState<PanelData>()
  const [editor, edit] = useState<Editor>()
  const can = (permission: string) => w.permissions?.includes(permission)
  const items = [
    { value: "warehouse", label: t("Warehouses", "Kho") },
    ...(can("org.manage")
      ? [
          { value: "settings", label: t("General", "Chung") },
          { value: "policies", label: t("Approval policies", "Chính sách duyệt") },
        ]
      : []),
    ...(can("member.manage") ? [{ value: "members", label: t("Members", "Thành viên") }] : []),
    ...(can("audit.read") ? [{ value: "audit", label: t("Audit", "Nhật ký") }] : []),
  ]
  async function load(name: string, change?: object) {
    if (pending) return
    if (name === "warehouse") {
      set(undefined)
      show(name)
      return
    }
    const reply = await act("foundation." + name, { change })
    if (reply?.panel) {
      show(name)
      set(reply.panel)
      edit(undefined)
      if (change) notify(t("Changes saved", "Đã lưu thay đổi"))
    }
  }
  const target = editor?.kind === "member" ? editor.member : undefined
  return (
    <>
      <div className="between">
        <Tabs items={items} value={tab} onChange={(name) => void load(name)} />
        {can("org.manage") && (
          <Button variant="outline" onClick={() => edit({ kind: "organization" })}>
            {t("Create organization", "Tạo tổ chức")}
          </Button>
        )}
      </div>
      {tab === "warehouse" ? (
        <Settings />
      ) : (
        <PageHeader title={items.find((item) => item.value === tab)?.label ?? w.name} subtitle={w.name} />
      )}
      {panel?.settings && (
        <form
          className="panel stack"
          key={panel.settings.version}
          onSubmit={async (e) => {
            e.preventDefault()
            const input = Object.fromEntries(new FormData(e.currentTarget))
            await load("settings", {
              ...input,
              version: panel.settings.version,
              tokenLimit: Number(input.tokenLimit),
              concurrency: Number(input.concurrency),
            })
          }}
        >
          <h2>{t("Organization defaults", "Thiết lập tổ chức")} · VND</h2>
          <div className="fields">
            <label className="field">
              {t("Organization name", "Tên tổ chức")}
              <input name="name" required maxLength={160} defaultValue={panel.settings.name} />
            </label>
            <label className="field">
              {t("Time zone", "Múi giờ")}
              <input name="timezone" required defaultValue={panel.settings.timezone} />
            </label>
            <label className="field">
              {t("Default language", "Ngôn ngữ mặc định")}
              <select name="language" defaultValue={panel.settings.language}>
                <option value="vi">Tiếng Việt</option>
                <option value="en">English</option>
              </select>
            </label>
          </div>
          <h3>{t("AI limits · providers disabled", "Giới hạn AI · nhà cung cấp đã tắt")}</h3>
          <div className="fields">
            <label className="field">
              {t("Tokens per day", "Token mỗi ngày")}
              <input
                type="number"
                required
                name="tokenLimit"
                min={1}
                max={10000000}
                defaultValue={panel.settings.tokenLimit}
              />
            </label>
            <label className="field">
              {t("Concurrent jobs", "Tác vụ đồng thời")}
              <input
                type="number"
                required
                name="concurrency"
                min={1}
                max={32}
                defaultValue={panel.settings.concurrency}
              />
            </label>
          </div>
          <div className="actions">
            <Button type="submit" disabled={pending}>
              {t("Save changes", "Lưu thay đổi")}
            </Button>
          </div>
        </form>
      )}
      {panel?.members && (
        <>
          <div className="between">
            <p>
              {t("Manage access for registered users.", "Quản lý quyền truy cập của người dùng đã đăng ký.")}
            </p>
            <Button onClick={() => edit({ kind: "member" })}>{t("Add member", "Thêm thành viên")}</Button>
          </div>
          <div className="table-wrap" role="region" tabIndex={0} aria-label={t("Members", "Thành viên")}>
            <table>
              <thead>
                <tr>
                  <th>{t("Name", "Tên")}</th>
                  <th>{t("Roles", "Vai trò")}</th>
                  <th>{t("Status", "Trạng thái")}</th>
                  <th>{t("Actions", "Thao tác")}</th>
                </tr>
              </thead>
              <tbody>
                {panel.members.map((m) => (
                  <tr key={m.id}>
                    <td>{m.name}</td>
                    <td>{m.roles.map((r) => t(r, roles[r])).join(", ")}</td>
                    <td>
                      <Status value={m.active ? "ACTIVE" : "INACTIVE"} />
                    </td>
                    <td>
                      {m.userId === actor.id ? (
                        t("You", "Bạn")
                      ) : (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => edit({ kind: "member", member: m })}
                        >
                          {t("Edit", "Sửa")}
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {panel?.policies && (
        <>
          <div className="between">
            <p>
              {t("Activation replaces the current policy.", "Kích hoạt sẽ thay thế chính sách hiện tại.")}
            </p>
            <Button onClick={() => edit({ kind: "policy" })}>{t("New policy", "Chính sách mới")}</Button>
          </div>
          {panel.policies.map((p) => (
            <article className="panel between" key={p.id}>
              <div>
                <h3>{p.name}</h3>
                <p>
                  {formatVnd(p.threshold, locale)} · {p.approvers} {t("approvers", "người duyệt")}
                </p>
              </div>
              {!p.enabledAt ? (
                <Button
                  disabled={pending}
                  variant="outline"
                  onClick={() => void load("policies", { id: p.id, version: p.version })}
                >
                  {t("Activate", "Kích hoạt")}
                </Button>
              ) : (
                <Status value={p.active ? "ACTIVE" : "ARCHIVED"} />
              )}
            </article>
          ))}
        </>
      )}
      {panel?.events && (
        <div className="stack">
          <div className="actions">
            <Button variant="outline" onClick={() => void load("audit")}>
              {t("Refresh", "Làm mới")}
            </Button>
          </div>
          {[...panel.events]
            .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
            .map((e) => (
              <details className="panel" key={e.id}>
                <summary>
                  {date(e.createdAt)} · {e.action} · {e.entity} · v{e.version}
                </summary>
                <p>{e.reason}</p>
                <p>
                  {t("Actor", "Người thực hiện")} · {e.actorId}
                </p>
                <p>
                  {t("Record", "Bản ghi")} · {e.entityId}
                </p>
                <p>
                  {t("Request", "Yêu cầu")} · {e.requestId}
                </p>
                <p>Trace · {e.traceId}</p>
              </details>
            ))}
        </div>
      )}
      {editor && (
        <Modal
          open
          onClose={() => edit(undefined)}
          title={
            target?.name ??
            (editor.kind === "organization"
              ? t("Create organization", "Tạo tổ chức")
              : editor.kind === "member"
                ? t("Add member", "Thêm thành viên")
                : t("New policy", "Chính sách mới"))
          }
        >
          <form
            className="stack"
            onSubmit={async (e) => {
              e.preventDefault()
              const form = new FormData(e.currentTarget)
              if (editor.kind === "organization") {
                await act("organization.create", Object.fromEntries(form))
                return
              }
              if (editor.kind === "policy") {
                await load("policies", {
                  ...Object.fromEntries(form),
                  approvers: Number(form.get("approvers")),
                })
                return
              }
              const roles = form.getAll("roles")
              if (!roles.length) {
                notify(t("Select at least one role.", "Chọn ít nhất một vai trò."))
                return
              }
              await load(
                "members",
                target
                  ? { id: target.id, version: target.version, roles, active: form.has("active") }
                  : { email: form.get("email"), roles },
              )
            }}
          >
            {editor.kind === "member" ? (
              <>
                {target ? (
                  <label className="row">
                    <input type="checkbox" name="active" defaultChecked={target.active} />
                    {t("Active membership", "Thành viên đang hoạt động")}
                  </label>
                ) : (
                  <label className="field">
                    Email
                    <input name="email" type="email" required />
                  </label>
                )}
                <fieldset className="fields">
                  <legend>{t("Roles", "Vai trò")}</legend>
                  {(Object.keys(roles) as Role[]).map((role) => (
                    <label key={role} className="row">
                      <input
                        name="roles"
                        value={role}
                        type="checkbox"
                        defaultChecked={target?.roles.includes(role)}
                      />
                      {t(role, roles[role])}
                    </label>
                  ))}
                </fieldset>
              </>
            ) : (
              <>
                <label className="field">
                  {t("Name", "Tên")}
                  <input name="name" required maxLength={160} />
                </label>
                {editor.kind === "organization" ? (
                  <label className="field">
                    {t("Organization code", "Mã tổ chức")}
                    <input name="slug" pattern="[a-z][a-z0-9\-]{2,39}" required />
                  </label>
                ) : (
                  <>
                    <label className="field">
                      {t("Threshold in VND", "Ngưỡng VND")}
                      <input name="threshold" inputMode="numeric" pattern="[1-9][0-9]{0,18}" required />
                    </label>
                    <label className="field">
                      {t("Independent approvers", "Người duyệt độc lập")}
                      <input type="number" min={1} max={5} name="approvers" required />
                    </label>
                  </>
                )}
              </>
            )}
            <div className="actions">
              <Button variant="outline" onClick={() => edit(undefined)}>
                {t("Cancel", "Hủy")}
              </Button>
              <Button type="submit" disabled={pending}>
                {t("Save", "Lưu")}
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}
