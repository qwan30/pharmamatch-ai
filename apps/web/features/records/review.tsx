import { useCallback, useEffect, useState } from "react"
import { useSearchParams } from "next/navigation"
import Link from "next/link"
import {
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  FileSpreadsheet,
  ScanText,
  SearchCheck,
  ShieldAlert,
  ZoomIn,
  ZoomOut,
} from "lucide-react"
import { Badge, Button, Empty, Modal, PageHeader, Search, Status, Tabs } from "@/components/ui"
import { useApp } from "@/lib/app"
import { allowed as routeAllowed } from "@/lib/navigation"
import type { DocRow, SourceDoc } from "@/lib/model"
import {
  activeDoc,
  criticalRow,
  mayReview,
  sourceAmounts,
  excludedReasons,
  matches,
  productMatches,
  unresolved,
  validValues,
} from "./format"
import { blocked, candidates, gates } from "./matching"
import { Apply, Summary } from "./inbox"
import { Back, fields, reasonLabel, Table } from "./shared"

type Selection = { doc: SourceDoc; row: DocRow }
function useNow() {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])
  return now
}
function priority({ row }: Selection) {
  if (row.status === "REJECTED_CONFLICT") return 0
  if (criticalRow(row)) return 1
  if (row.reason === "MISSING_VALUES") return 3
  return 2
}
export function Queue({ documents: reviewDocs }: { documents: SourceDoc[] }) {
  const { w, t, actor, act, pending, go } = useApp()
  const documents = routeAllowed(actor, "/documents")
  const [search, setSearch] = useState("")
  const [filter, setFilter] = useState("")
  const now = useNow()
  const tasks = reviewDocs
    .filter(activeDoc)
    .flatMap((doc) => doc.rows.filter(unresolved).map((row) => ({ doc, row })))
    .sort((a, b) => priority(a) - priority(b))
  const filtered = tasks.filter(({ row, doc }) => matches(search, row.raw, doc.name, doc.id))
  const owner = (r: DocRow) => (Number(r.lease) > now ? r.assigned : undefined)
  const groups = [
    { value: "", label: t("All tasks", "Tất cả"), rows: filtered },
    { value: "open", label: t("Unclaimed", "Chưa nhận"), rows: filtered.filter((a) => !owner(a.row)) },
    {
      value: "mine",
      label: t("Assigned to me", "Của tôi"),
      rows: filtered.filter((a) => owner(a.row) === actor.id),
    },
    {
      value: "escalated",
      label: t("Escalated", "Đã chuyển cấp"),
      rows: filtered.filter((a) => a.row.escalated),
    },
  ]
  return (
    <>
      <PageHeader
        title={t("Review queue", "Hàng đợi duyệt")}
        subtitle={t(
          "Identity conflicts appear first. Claims last 15 minutes.",
          "Ưu tiên xung đột định danh. Thời gian nhận xử lý là 15 phút.",
        )}
      >
        {documents && (
          <Button asChild variant="outline">
            <Link href="/documents">{t("Documents", "Chứng từ")}</Link>
          </Button>
        )}
      </PageHeader>
      <div className="panel stack">
        <div className="between">
          <Tabs
            value={filter}
            onChange={setFilter}
            items={groups.map((g) => ({ ...g, count: g.rows.length }))}
          />
          <Search value={search} onChange={setSearch} placeholder={t("Search source rows", "Tìm dòng nguồn")} />
        </div>
        {!tasks.length ? (
          <Empty title={t("Review complete", "Đã duyệt xong")} />
        ) : (
          <Table
            rows={groups.find((g) => g.value === filter)?.rows ?? []}
            head={
              <>
                <th>{t("Source row", "Dòng nguồn")}</th>
                <th>{t("Issue", "Vấn đề")}</th>
                <th>{t("Document", "Chứng từ")}</th>
                <th>{t("Reviewer", "Người duyệt")}</th>
                <th>{t("Action", "Thao tác")}</th>
              </>
            }
            render={({ doc, row }) => {
              const href = "/review/" + doc.id + "-" + row.id
              return (
                <tr key={doc.id + "-" + row.id}>
                  <td>
                    <Link href={href} className="link rec-name">
                      {row.raw}
                    </Link>
                    <div className="small muted">
                      {row.source} · v{row.version}
                    </div>
                  </td>
                  <td>
                    <Status value={row.status} />{" "}
                    {row.escalated && <Badge tone="warning">{t("Escalated", "Đã chuyển cấp")}</Badge>}
                    <div className="muted small">{reasonLabel(t, row.reason)}</div>
                  </td>
                  <td>
                    {documents ? (
                      <Link href={"/documents/" + doc.id} className="link">
                        {doc.name}
                      </Link>
                    ) : (
                      doc.id
                    )}
                  </td>
                  <td>
                    {owner(row) === actor.id
                      ? t("You", "Bạn")
                      : (w.members.find((m) => m.id === owner(row))?.name ?? t("Unclaimed", "Chưa nhận"))}
                  </td>
                  <td>
                    {!owner(row) && mayReview(actor, row) ? (
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={pending}
                        onClick={async () => {
                          if (
                            await act("records.review", {
                              id: doc.id,
                              row: row.id,
                              decision: "claim",
                              version: row.version,
                            })
                          )
                            go(href)
                        }}
                      >
                        {t("Claim & review", "Nhận và duyệt")}
                      </Button>
                    ) : (
                      <Link className="link" href={href}>
                        {t("Inspect", "Kiểm tra")}
                      </Link>
                    )}
                  </td>
                </tr>
              )
            }}
          />
        )}
      </div>
    </>
  )
}
type Decision = "correct" | "confirm" | "exclude" | "escalate" | "reopen"
function Reviewer({ doc, row }: { doc: SourceDoc; row: DocRow }) {
  const { w, t, act, pending, actor, money } = useApp()
  const [candidate, setCandidate] = useState("")
  const [query, setQuery] = useState("")
  const [dialog, setDialog] = useState<Decision>()
  const [panel, setPanel] = useState("source")
  const [zoom, setZoom] = useState(100)
  const names = fields(t)
  const labels = {
    correct: t("Correct & rematch", "Sửa và đối chiếu lại"),
    confirm: t("Confirm match", "Xác nhận khớp"),
    exclude: t("Exclude row", "Loại dòng"),
    escalate: t("Escalate", "Chuyển cấp"),
    reopen: t("Reopen row", "Mở lại dòng"),
  }
  const now = useNow()
  const left = Math.max(0, Math.ceil(((row.lease ?? 0) - now) / 1000))
  const permitted = mayReview(actor, row)
  const owned = permitted && left > 0 && row.assigned === actor.id
  const editable = unresolved(row) && activeDoc(doc)
  const amounts = sourceAmounts(row, doc.kind)
  const found = query
    ? w.products.filter((p) => productMatches(query, p))
    : candidates(row, w.products, doc.supplier)
  const shown = found.find((p) => p.id === candidate) ?? found[0]
  const selected = shown?.id === candidate
  const results = shown ? gates(row, shown, doc.supplier) : []
  const failed = results.filter((g) => g.verdict === "CONFLICT")
  const allowed = shown && !blocked(results) && validValues(row, doc.kind) && row.status !== "REJECTED_CONFLICT"
  const verdicts: Record<string, string> = {
    CONFLICT: t("Conflict", "Xung đột"),
    UNKNOWN: t("Unknown", "Chưa rõ"),
    PASS: t("Pass", "Đạt"),
    NOT_APPLICABLE: "—",
  }
  const evidence = row.evidence
  const request = async (decision: string, extra = {}) => {
    const result = await act("records.review", {
      id: doc.id,
      row: row.id,
      version: row.version,
      decision,
      ...extra,
    })
    if (result) setDialog(undefined)
  }
  const claimText = owned
    ? t("Claimed by you", "Bạn đang xử lý")
    : left
      ? (w.members.find((m) => m.id === row.assigned)?.name ?? t("Claimed", "Đã nhận"))
      : t("Unclaimed", "Chưa nhận")
  const paneNames = [t("Source", "Nguồn"), t("Fields", "Trường"), t("Candidates", "Ứng viên")]
  return (
    <>
      <div className="between rec-owner">
        <div className="row">
          <Status value={row.status} />
          <strong className="rec-name">{row.raw}</strong>
          <span className="small muted">v{row.version}</span>
        </div>
        {editable && (
          <div className="row">
            <span className="small muted">
              {claimText} {left > 0 && Math.floor(left / 60) + ":" + String(left % 60).padStart(2, "0")}
            </span>
            {owned ? (
              <>
                <Button size="sm" variant="outline" disabled={pending} onClick={() => void request("claim")}>
                  {t("Extend", "Gia hạn")}
                </Button>
                <Button size="sm" variant="outline" disabled={pending} onClick={() => void request("release")}>
                  {t("Release", "Trả lại")}
                </Button>
              </>
            ) : (
              <Button
                size="sm"
                disabled={pending || !!left || !permitted}
                onClick={() => void request("claim")}
              >
                {t("Claim task", "Nhận tác vụ")}
              </Button>
            )}
          </div>
        )}
      </div>
      {!permitted && (
        <p className="notice warning">
          {criticalRow(row)
            ? t(
                "A qualified reviewer or catalog manager must resolve this task.",
                "Yêu cầu người duyệt đủ thẩm quyền hoặc quản lý danh mục xử lý tác vụ này.",
              )
            : t(
                "Only buyers and reviewers can resolve ordinary tasks.",
                "Chỉ nhân viên mua hàng và người duyệt có thể xử lý tác vụ thông thường.",
              )}
        </p>
      )}
      {row.escalated && permitted && (
        <p className="notice warning">
          {t("Escalated to a qualified reviewer", "Đã chuyển cho người duyệt có thẩm quyền")}
        </p>
      )}
      {(failed.length > 0 || row.status === "REJECTED_CONFLICT") && (
        <div className="notice danger rec-alert" data-testid="conflict-reason">
          <ShieldAlert size={18} />
          <div>
            <strong>{t("Blocked by identity checks", "Bị chặn bởi kiểm tra định danh")}</strong>
            {failed.map((g) => (
              <div key={g.code}>
                {g.code} · {names[g.field]} · {g.actual || "—"} ≠ {g.expected || "—"}
              </div>
            ))}
            <div>
              {t(
                "Use verified evidence or exclude the row. This conflict cannot be overridden.",
                "Dùng bằng chứng đã xác minh hoặc loại dòng. Không thể bỏ qua xung đột.",
              )}
            </div>
          </div>
        </div>
      )}
      <div className="rec-mobile-tabs">
        <Tabs
          items={["source", "fields", "candidates"].map((value, i) => ({ value, label: paneNames[i] }))}
          value={panel}
          onChange={setPanel}
        />
      </div>
      <div className="rec-panes" data-active={panel}>
        <section className="panel rec-pane" data-pane="source">
          <h3>
            <FileSpreadsheet />
            {paneNames[0]}
          </h3>
          <div className="between">
            <span className="small muted rec-name">{doc.name}</span>
            <div className="row">
              <Button
                variant="ghost"
                size="icon"
                aria-label={t("Zoom out", "Thu nhỏ")}
                disabled={zoom <= 75}
                onClick={() => setZoom(zoom - 25)}
              >
                <ZoomOut />
              </Button>
              <button className="link" onClick={() => setZoom(100)}>
                {zoom}%
              </button>
              <Button
                variant="ghost"
                size="icon"
                aria-label={t("Zoom in", "Phóng to")}
                disabled={zoom >= 200}
                onClick={() => setZoom(zoom + 25)}
              >
                <ZoomIn />
              </Button>
            </div>
          </div>
          <div
            className="rec-sheet"
            role="region"
            aria-label={t("Source text", "Văn bản nguồn")}
            tabIndex={0}
            style={{ fontSize: zoom + "%" }}
          >
            {doc.rows.slice(Math.max(0, doc.rows.indexOf(row) - 1), doc.rows.indexOf(row) + 2).map((r) => (
              <div key={r.id} data-current={r === row}>
                <strong>{r.source}</strong>
                <p>{r.original}</p>
              </div>
            ))}
          </div>
          {evidence && (
            <div className="rec-source">
              <strong>
                {t("Supporting sheet", "Trang bổ sung")} {evidence.source}
              </strong>
              <p>
                {Object.entries(evidence)
                  .filter(([k]) => k !== "source")
                  .map(([, v]) => v)
                  .join(" · ")}
              </p>
            </div>
          )}
          <p className="small muted">
            {t("Source text", "Văn bản nguồn")} · {doc.id} · {t("Run", "Lần chạy")} {doc.run}
          </p>
        </section>
        <section className="panel rec-pane" data-pane="fields">
          <h3>
            <ScanText />
            {t("Extracted fields", "Trường đã trích xuất")}
          </h3>
          <p className="notice">{reasonLabel(t, row.reason)}</p>
          <dl className="rec-values">
            <div>
              <dt>{t("Quantity (packs)", "Số lượng (hộp)")}</dt>
              <dd>{row.quantity ?? "—"}</dd>
            </div>
            <div>
              <dt>{t("Price per pack", "Giá mỗi hộp")}</dt>
              <dd>{row.price === null ? "—" : money(row.price)}</dd>
            </div>
            {Object.entries(row.observed ?? {})
              .filter(([k]) => Object.hasOwn(names, k))
              .map(([k, v]) => (
                <div key={k}>
                  <dt>{names[k]}</dt>
                  <dd>{v || "—"}</dd>
                </div>
              ))}
          </dl>
          {row.corrected && <Badge tone="success">{t("Correction recorded", "Đã ghi nhận chỉnh sửa")}</Badge>}
          {editable &&
            permitted &&
            (evidence || amounts) &&
            !row.corrected &&
            (mayReview(actor, row, "correct") ? (
              <Button disabled={!owned || pending} variant="outline" onClick={() => setDialog("correct")}>
                {labels.correct}
              </Button>
            ) : (
              <p className="notice warning">
                {t(
                  "Escalate for a reviewer to verify the source.",
                  "Chuyển cấp để người duyệt xác minh nguồn.",
                )}
              </p>
            ))}
        </section>
        <section className="panel rec-pane rec-candidates" data-pane="candidates">
          <h3>
            <SearchCheck />
            {t("Candidate comparison", "So sánh ứng viên")}
          </h3>
          <Search
            value={query}
            onChange={(q) => {
              setQuery(q)
              setCandidate("")
            }}
            placeholder={t("Search catalog", "Tìm trong danh mục")}
          />
          {!shown ? (
            <p className="notice">
              {t(
                "No candidates. Try a different name or SKU.",
                "Không có ứng viên. Tìm theo tên hoặc SKU khác.",
              )}
            </p>
          ) : (
            <>
              <label className="field">
                {t("Choose exact SKU", "Chọn SKU chính xác")}
                <select value={selected ? candidate : ""} onChange={(e) => setCandidate(e.target.value)}>
                  <option value="">{t("Select after review", "Chọn sau khi kiểm tra")}</option>
                  {found.map((p) => (
                    <option value={p.id} disabled={!p.active} key={p.id}>
                      {p.id} · {p.manufacturer}
                    </option>
                  ))}
                </select>
              </label>
              <div>
                <Link href={"/catalog/" + shown.id} className="link">
                  {shown.id} · v{shown.version}
                </Link>
                <p>
                  {shown.name} · {shown.manufacturer}
                </p>
              </div>
              <div
                className="rec-gates"
                role="region"
                aria-label={t("Identity checks", "Kiểm tra định danh")}
                tabIndex={0}
              >
                {results.map((g) => (
                  <div key={g.code}>
                    <span>
                      <span className="small muted">
                        {g.code} · {names[g.field]}
                      </span>
                      <br />
                      {g.expected || g.actual || "—"}
                    </span>
                    <Badge
                      tone={
                        g.verdict === "PASS"
                          ? "success"
                          : g.verdict === "CONFLICT"
                            ? "danger"
                            : g.verdict === "UNKNOWN"
                              ? "warning"
                              : "neutral"
                      }
                    >
                      {verdicts[g.verdict]}
                    </Badge>
                  </div>
                ))}
              </div>
              <span className="muted small">
                {t("Deterministic identity checks · v1", "Đối chiếu định danh theo quy tắc · v1")}
              </span>
            </>
          )}
        </section>
      </div>
      {activeDoc(doc) && permitted && (
        <div className="panel between rec-decisions">
          <span className="muted small">
            {editable
              ? !owned
                ? t("Claim to make a decision.", "Nhận tác vụ để xử lý.")
                : allowed
                  ? t("Select the verified SKU to confirm.", "Chọn SKU đã xác minh để xác nhận.")
                  : reasonLabel(t, row.reason)
              : reasonLabel(t, row.reason)}
          </span>
          <div className="row">
            {editable ? (
              <>
                <Button
                  variant="outline"
                  disabled={!owned || pending || row.escalated}
                  onClick={() => setDialog("escalate")}
                >
                  {labels.escalate}
                </Button>
                <Button variant="danger" disabled={!owned || pending} onClick={() => setDialog("exclude")}>
                  {labels.exclude}
                </Button>
                <Button
                  disabled={!owned || pending || !allowed || !selected}
                  onClick={() => setDialog("confirm")}
                >
                  {labels.confirm}
                </Button>
              </>
            ) : (
              <Button variant="outline" disabled={pending} onClick={() => setDialog("reopen")}>
                {labels.reopen}
              </Button>
            )}
          </div>
        </div>
      )}
      {row.notes.length > 0 && (
        <details className="panel rec-history">
          <summary>{t("Revision history", "Lịch sử phiên bản")}</summary>
          {row.notes.map((n, i) => (
            <p key={i}>{n}</p>
          ))}
        </details>
      )}
      {dialog && (
        <Modal
          open
          onClose={() => setDialog(undefined)}
          title={labels[dialog]}
          description={doc.name + " · " + row.source + " · " + row.raw}
        >
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault()
              const body = Object.fromEntries(new FormData(e.currentTarget))
              void request(dialog, body)
            }}
          >
            {dialog === "correct" && evidence && (
              <>
                <p className="rec-source">
                  {t("Supporting sheet", "Trang bổ sung")} {Object.values(evidence).join(" · ")}
                </p>
                <label className="field">
                  {t("SKU from evidence", "SKU từ bằng chứng")}
                  <input required name="sku" placeholder={evidence.sku} maxLength={60} />
                </label>
              </>
            )}
            {dialog === "correct" && amounts && (
              <>
                <div className="rec-source">
                  {row.source} · {row.original}
                </div>
                <div className="fields">
                  <label className="field">
                    {t("Quantity (packs)", "Số lượng (hộp)")}
                    <input
                      name="quantity"
                      type="number"
                      required
                      min={1}
                      max={100000}
                      defaultValue={row.quantity ?? ""}
                      readOnly={row.quantity !== null}
                    />
                  </label>
                  {amounts.price !== null && (
                    <label className="field">
                      {t("Price per pack (VND)", "Giá mỗi hộp (VND)")}
                      <input
                        name="price"
                        type="number"
                        required
                        min={1}
                        max={1000000000}
                        defaultValue={row.price ?? ""}
                        readOnly={row.price !== null}
                      />
                    </label>
                  )}
                </div>
              </>
            )}
            {dialog === "confirm" ? (
              <>
                <input type="hidden" name="sku" value={candidate} />
                <p>
                  {candidate} · {shown?.name} · {shown?.strength} · {shown?.pack}
                </p>
              </>
            ) : dialog === "exclude" ? (
              <label className="field">
                {t("Exclusion reason", "Lý do loại")}
                <select
                  name="reason"
                  required
                  defaultValue={row.status === "REJECTED_CONFLICT" ? "CONFLICT_UNRESOLVED" : ""}
                >
                  <option value="">{t("Select a reason", "Chọn lý do")}</option>
                  {excludedReasons.map((k) => (
                    <option key={k} value={k}>
                      {reasonLabel(t, k)}
                    </option>
                  ))}
                </select>
              </label>
            ) : (
              <label className="field">
                {t("Reason", "Lý do")}
                <textarea name="reason" required maxLength={250} />
              </label>
            )}
            <div className="actions">
              <Button variant="outline" onClick={() => setDialog(undefined)}>
                {t("Cancel", "Hủy")}
              </Button>
              <Button
                variant={dialog === "exclude" ? "destructive" : "primary"}
                type="submit"
                disabled={pending || (dialog !== "reopen" && !owned)}
              >
                {labels[dialog]}
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}

export function Review({ doc, taskRow }: { doc: SourceDoc; taskRow?: string }) {
  const { t, actor, go } = useApp()
  const documents = routeAllowed(actor, "/documents")
  const params = useSearchParams()
  const id = taskRow ?? params.get("row")
  const row = id !== null ? doc.rows.find((r) => r.id === id) : (doc.rows.find(unresolved) ?? doc.rows[0])
  const setId = useCallback(
    (nextId: string) => {
      if (taskRow) go("/review/" + doc.id + "-" + nextId)
      else window.history.replaceState(null, "", "?row=" + nextId)
    },
    [taskRow, doc.id, go],
  )
  const index = row ? doc.rows.indexOf(row) : -1
  const next = [...doc.rows.slice(index + 1), ...doc.rows.slice(0, index)].find(unresolved)
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.altKey && e.key.toLowerCase() === "n" && next && !document.querySelector('[role="dialog"]')) {
        e.preventDefault()
        setId(next.id)
      }
    }
    window.addEventListener("keydown", key)
    return () => window.removeEventListener("keydown", key)
  }, [next, setId])
  if (!row || (!activeDoc(doc) && doc.status !== "APPLIED"))
    return (
      <Empty title={t("Review task not found", "Không tìm thấy tác vụ duyệt")}>
        <Back href="/review">{t("Review queue", "Hàng đợi duyệt")}</Back>
      </Empty>
    )
  return (
    <>
      <div className="between">
        <Back href="/review">{t("Review queue", "Hàng đợi duyệt")}</Back>
        {documents ? (
          <Link className="link rec-name" href={"/documents/" + doc.id}>
            {doc.name}
          </Link>
        ) : (
          <span className="muted">{doc.id}</span>
        )}
      </div>
      <PageHeader
        title={t("Document review", "Duyệt chứng từ")}
        subtitle={
          documents ? (
            <Summary doc={doc} />
          ) : (
            t("Critical review tasks only", "Chỉ các tác vụ cần quyền duyệt đặc biệt")
          )
        }
      >
        {documents && <Apply doc={doc} />}
      </PageHeader>
      <div className="between">
        <div className="row">
          <Button
            variant="outline"
            size="icon"
            aria-label={t("Previous row", "Dòng trước")}
            disabled={!index}
            onClick={() => setId(doc.rows[index - 1].id)}
          >
            <ChevronLeft />
          </Button>
          <select
            className="rec-row-selector"
            aria-label={t("Source row", "Dòng nguồn")}
            value={row.id}
            onChange={(e) => setId(e.target.value)}
          >
            {doc.rows.map((r) => (
              <option key={r.id} value={r.id}>
                #{r.id} · {r.raw}
              </option>
            ))}
          </select>
          <Button
            variant="outline"
            size="icon"
            aria-label={t("Next row", "Dòng sau")}
            disabled={index === doc.rows.length - 1}
            onClick={() => setId(doc.rows[index + 1].id)}
          >
            <ChevronRight />
          </Button>
        </div>
        <Button variant="ghost" disabled={!next} onClick={() => next && setId(next.id)} title="Alt+N">
          {t("Next unresolved", "Dòng chưa xử lý tiếp theo")}
          <ArrowRight />
        </Button>
      </div>
      <Reviewer key={row.id + "-" + row.version} doc={doc} row={row} />
    </>
  )
}
