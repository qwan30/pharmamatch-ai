"use client"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { z } from "zod"
import { Plus, Pencil } from "lucide-react"
import { useApp } from "@/lib/app"
import type { Member, Role, Warehouse } from "@/lib/model"
import { roles } from "@/lib/labels"
import { PageHeader, Status, Button, Tabs, Modal, Badge } from "@/components/ui"
const preferences = z.object({
  name: z.string().trim().min(2).max(80),
  locale: z.enum(["en", "vi"]),
  tokens: z.int().min(100).max(1000000),
  concurrency: z.int().min(1).max(16),
})
function Preferences() {
  const { t, w, pending, act, notify, setLocale } = useApp()
  const { register, handleSubmit, formState } = useForm<z.infer<typeof preferences>>({
    resolver: zodResolver(preferences),
    defaultValues: { name: w.name, ...w.preferences },
  })
  return (
    <form
      className="panel stack"
      onSubmit={handleSubmit(async (values) => {
        if (await act("settings.preferences", values)) {
          setLocale(values.locale)
          notify(t("Settings saved", "Đã lưu cài đặt"))
        }
      })}
    >
      <h2>{t("Organization", "Tổ chức")}</h2>
      <div className="fields">
        <label className="field">
          {t("Organization name", "Tên tổ chức")}
          <input required minLength={2} maxLength={80} {...register("name")} />
        </label>
        <label className="field">
          {t("Default language", "Ngôn ngữ mặc định")}
          <select {...register("locale")}>
            <option value="en">English</option>
            <option value="vi">Tiếng Việt</option>
          </select>
        </label>
      </div>
      <div className="muted">Asia/Ho_Chi_Minh · VND</div>
      <h3>{t("AI usage limits", "Giới hạn sử dụng AI")}</h3>
      <p className="notice">
        {t(
          "Local rules are active. The external provider is disconnected. Limits are saved for provider configuration.",
          "Đang dùng quy tắc cục bộ. Nhà cung cấp bên ngoài chưa kết nối. Giới hạn được lưu làm cấu hình.",
        )}
      </p>
      <div className="fields">
        <label className="field">
          {t("Tokens per day", "Token mỗi ngày")}
          <input
            type="number"
            required
            min={100}
            max={1000000}
            {...register("tokens", { valueAsNumber: true })}
          />
        </label>
        <label className="field">
          {t("Concurrent jobs", "Tác vụ đồng thời")}
          <input
            type="number"
            required
            min={1}
            max={16}
            {...register("concurrency", { valueAsNumber: true })}
          />
        </label>
      </div>
      {!!Object.keys(formState.errors).length && (
        <p className="notice danger">
          {t("Check the organization name and limits.", "Kiểm tra tên tổ chức và giới hạn.")}
        </p>
      )}
      <div className="actions">
        <Button type="submit" disabled={pending}>
          {t("Save changes", "Lưu thay đổi")}
        </Button>
      </div>
    </form>
  )
}
type Edit =
  | { kind: "warehouse"; item?: Warehouse }
  | { kind: "member"; item?: Member }
  | { kind: "policy"; item?: undefined }
function Editor({ edit, close }: { edit: Edit; close: () => void }) {
  const { t, act, pending, notify, session } = useApp()
  const { item, kind } = edit
  const [invite, showInvite] = useState("")
  const [error, setError] = useState(false)
  if (invite)
    return (
      <Modal open onClose={close} title={t("Local invitation", "Lời mời cục bộ")}>
        <div className="stack">
          <p>
            {t(
              "Use this code on the invitation screen in this browser within 30 minutes. No email was sent.",
              "Nhập mã trên trang lời mời trong trình duyệt này trong 30 phút. Không gửi email.",
            )}
          </p>
          <label className="field">
            {t("Invitation code", "Mã mời")}
            <input readOnly value={invite} onFocus={(e) => e.target.select()} />
          </label>
          <Button onClick={close}>{t("Done", "Xong")}</Button>
        </div>
      </Modal>
    )
  const member = kind === "member"
  const warehouse = kind === "warehouse"
  const label = warehouse
    ? t("warehouse", "kho")
    : member
      ? t("member", "thành viên")
      : t("approval policy", "chính sách duyệt")
  return (
    <Modal open title={(item ? t("Edit ", "Sửa ") : t("Add ", "Thêm ")) + label} onClose={close}>
      <form
        className="stack"
        onSubmit={async (e) => {
          e.preventDefault()
          const form = new FormData(e.currentTarget)
          const common = { name: form.get("name"), id: item?.id, active: form.has("active") }
          if (member && !form.has("roles")) {
            setError(true)
            return
          }
          const payload = member
            ? { ...common, roles: form.getAll("roles"), qualified: form.has("qualified") }
            : warehouse
              ? {
                  ...common,
                  ...(!session.demo && edit.kind === "warehouse" && edit.item
                    ? { version: edit.item.version }
                    : {}),
                  code: form.get("code"),
                  location: form.get("location"),
                }
              : { name: common.name, steps: Number(form.get("steps")) }
          const result = await act(form.has("invite") ? "settings.invite" : "settings." + kind, payload)
          if (result?.invite) {
            showInvite(result.invite)
            return
          }
          if (result) {
            close()
            notify(t("Changes saved", "Đã lưu thay đổi"))
          }
        }}
      >
        <label className="field">
          {t("Name", "Tên")}
          <input name="name" defaultValue={item?.name} required minLength={2} maxLength={80} />
        </label>
        {edit.kind === "warehouse" && (
          <div className="fields">
            <label className="field">
              {t("Code", "Mã kho")}
              <input
                name="code"
                pattern="[A-Za-z0-9\-]{2,18}"
                title={t("2–18 letters, numbers or hyphens", "2–18 chữ cái, số hoặc dấu gạch ngang")}
                required
                defaultValue={edit.item?.code}
              />
            </label>
            <label className="field">
              {t("Location", "Vị trí")}
              <input
                name="location"
                required
                minLength={2}
                maxLength={80}
                defaultValue={edit.item?.location}
              />
            </label>
          </div>
        )}
        {edit.kind === "member" && (
          <fieldset className="fields">
            <legend className="mb-2">{t("Roles", "Vai trò")}</legend>
            {(Object.keys(roles) as Role[]).map((r) => (
              <label key={r} className="row">
                <input name="roles" type="checkbox" value={r} defaultChecked={edit.item?.roles.includes(r)} />
                {t(r, roles[r])}
              </label>
            ))}
            <label className="row">
              <input name="qualified" type="checkbox" defaultChecked={edit.item?.qualified} />
              {t("Qualified reviewer", "Kiểm duyệt viên đủ điều kiện")}
            </label>
            {!item && (
              <label className="row">
                <input type="checkbox" name="invite" />
                {t("Require invitation code", "Yêu cầu mã mời")}
              </label>
            )}
            {error && <p role="alert">{t("Choose at least one role.", "Chọn ít nhất một vai trò.")}</p>}
          </fieldset>
        )}
        {kind === "policy" ? (
          <>
            <label className="field">
              {t("Independent decisions required", "Số quyết định độc lập cần có")}
              <select name="steps">
                <option>1</option>
                <option>2</option>
              </select>
            </label>
            <p className="notice">
              {t(
                "Publishing replaces the active policy for future submissions. Existing reviews retain their steps.",
                "Chỉ áp dụng cho đơn gửi sau khi công bố. Các yêu cầu đang duyệt giữ nguyên quy trình.",
              )}
            </p>
          </>
        ) : (
          <label className="row">
            <input name="active" type="checkbox" defaultChecked={item?.active ?? true} />
            {t("Active", "Hoạt động")}
          </label>
        )}
        <div className="actions">
          <Button variant="outline" onClick={close}>
            {t("Cancel", "Hủy")}
          </Button>
          <Button type="submit" disabled={pending}>
            {kind === "policy" ? t("Publish policy", "Công bố chính sách") : t("Save", "Lưu")}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
export default function Settings() {
  const { t, w, actor, session, can } = useApp()
  const manage = session.demo ? can("Admin") : !!w.permissions?.includes("org.manage")
  const [tab, select] = useState(session.demo ? "general" : "warehouse")
  const [edit, set] = useState<Edit | null>(null)
  const members = tab === "member",
    warehouses = tab === "warehouse"
  const policy = tab === "policy"
  const items = ([
    ["general", t("General", "Chung")],
    ["member", t("Members", "Thành viên")],
    ["warehouse", t("Warehouses", "Kho")],
    ["policy", t("Approval policies", "Chính sách duyệt")],
  ] as const).map(([value, label]) => ({ value, label }))
  return (
    <>
      <PageHeader title={t("Settings", "Cài đặt")} subtitle={w.name} />
      {session.demo && <Tabs items={items} value={tab} onChange={select} />}
      {tab === "general" ? (
        <Preferences />
      ) : (
        <>
          <div className="between">
            <h2>{items.find((i) => i.value === tab)?.label}</h2>
            {manage && (
              <Button
                onClick={() =>
                  set({ kind: members ? "member" : warehouses ? "warehouse" : "policy" } as Edit)
                }
              >
                <Plus />
                {members
                  ? t("Add member", "Thêm thành viên")
                  : warehouses
                    ? t("Add warehouse", "Thêm kho")
                    : t("New policy", "Chính sách mới")}
              </Button>
            )}
          </div>
          {members && (
            <p className="notice">
              {t(
                "Members are local profiles. Switch users from the account menu. No invitations are sent.",
                "Thành viên là tài khoản mẫu. Đổi người dùng từ trình đơn tài khoản. Không gửi thư mời.",
              )}
            </p>
          )}
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{t("Name", "Tên")}</th>
                  <th>
                    {members
                      ? t("Roles", "Vai trò")
                      : warehouses
                        ? t("Location", "Vị trí")
                        : t("Approvers", "Người duyệt")}
                  </th>
                  <th>{t("Status", "Trạng thái")}</th>
                  {!policy && manage && <th>{t("Actions", "Thao tác")}</th>}
                </tr>
              </thead>
              <tbody>
                {members &&
                  w.members.map((m) => (
                    <tr key={m.id}>
                      <td>{m.name}</td>
                      <td>
                        <div className="row">
                          {m.roles.map((r) => (
                            <Badge key={r}>{t(r, roles[r])}</Badge>
                          ))}
                        </div>
                      </td>
                      <td>
                        <Status value={m.active ? "ACTIVE" : "INACTIVE"} />
                      </td>
                      <td>
                        {actor.id === m.id ? (
                          t("You", "Bạn")
                        ) : (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => set({ kind: "member", item: m })}
                          >
                            <Pencil />
                            {t("Edit", "Sửa")}
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                {warehouses &&
                  w.warehouses.map((h) => (
                    <tr key={h.id}>
                      <td>
                        {h.name}
                        <div className="muted">
                          {h.code} · v{h.version}
                        </div>
                      </td>
                      <td>{h.location}</td>
                      <td>
                        <Status value={h.active ? "ACTIVE" : "ARCHIVED"} />
                      </td>
                      {manage && (
                        <td>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => set({ kind: "warehouse", item: h })}
                          >
                            <Pencil />
                            {t("Edit", "Sửa")}
                          </Button>
                        </td>
                      )}
                    </tr>
                  ))}
                {policy &&
                  w.policies?.map((p, i, a) => (
                    <tr key={p.name}>
                      <td>
                        {p.name} · v{a.length - i}
                      </td>
                      <td>{p.steps}</td>
                      <td>
                        <Status value={p.active ? "ACTIVE" : "ARCHIVED"} />
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {edit && <Editor edit={edit} close={() => set(null)} />}
    </>
  )
}
