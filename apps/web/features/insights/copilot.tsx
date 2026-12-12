import { useEffect, useRef, useState } from "react"
import Link from "next/link"
import { ArrowRight, ArrowUp, BookOpen, CheckCircle2, Clock3, MessageSquare, Plus, Sparkles } from "lucide-react"
import { useApp } from "@/lib/app"
import type { Message, Thread } from "@/lib/model"
import { allowed } from "@/lib/navigation"
import { Badge, Button, Empty, Modal, PageHeader, Status } from "@/components/ui"
import { validOrder } from "@/features/purchasing/calculations"

function Proposal({
  proposal,
  thread,
  index,
  retry,
}: {
  proposal: NonNullable<Message["proposal"]>
  thread: string
  index: number
  retry: () => void
}) {
  const { w, act, pending, t, money, can, go } = useApp()
  const { order, status, expires } = proposal
  const [open, setOpen] = useState(false)
  const [now, setNow] = useState(Date.now)
  const seconds = Math.max(0, Math.ceil((expires - now) / 1000))
  const active = status === "PENDING"
  const expired = !seconds
  const stale = active && !validOrder(w, order)
  useEffect(() => {
    if (!active || expired) return
    const interval = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(interval)
  }, [active, expired])
  const confirm = async () => {
    const result = await act("insights.confirm", { thread, index })
    if (result?.href) {
      setOpen(false)
      go(result.href)
    }
  }
  const cancel = () => act("insights.cancel", { thread, index })
  const attrs = [
    [t("Supplier", "Nhà cung cấp"), w.suppliers.find((s) => s.id === order.supplier)?.name + " · " + order.supplier],
    [t("Warehouse", "Kho"), w.warehouses.find((h) => h.id === order.warehouse)?.name + " · " + order.warehouse],
    [t("Offer", "Báo giá"), order.lines[0].offer + " v" + order.lines[0].offerVersion],
    ...order.lines.map((l) => [
      l.sku + " v" + l.skuVersion,
      l.qty + " " + t("packs", "hộp") + " × " + money(l.price),
    ]),
    [t("Subtotal", "Trước thuế"), money(order.subtotal)],
    [t("Demo tax (5%)", "Thuế mô phỏng (5%)"), money(order.tax)],
    [t("Total", "Tổng cộng"), money(order.total)],
  ]
  const body = (
    <dl className="ins-attrs">
      {attrs.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd className="numeric">{value}</dd>
        </div>
      ))}
    </dl>
  )
  const warning = expired
    ? t("This preview expired. Request a new one.", "Bản xem trước đã hết hạn. Hãy yêu cầu lại.")
    : stale
      ? t(
          "Order terms changed. Request a new preview.",
          "Điều kiện đơn hàng đã thay đổi. Hãy yêu cầu bản xem trước mới.",
        )
      : ""
  return (
    <section className="ins-proposal stack">
      <div className="between">
        <h3>{t("Purchase order proposal", "Đề xuất đơn mua hàng")}</h3>
        {active && !expired ? (
          <span className="row small numeric">
            <Clock3 size={14} />
            {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")}
          </span>
        ) : (
          <Status value={active ? "EXPIRED" : status} />
        )}
      </div>
      {body}
      {active && (
        <>
          <div className={warning ? "notice warning" : "notice"}>
            {warning ||
              t(
                "Simulation only. Confirmation creates a draft for you to review.",
                "Chỉ mô phỏng. Xác nhận sẽ tạo đơn nháp để bạn xem lại.",
              )}
          </div>
          {can("Buyer") && (
            <div className="row">
              <Button variant="outline" size="sm" disabled={pending} onClick={cancel}>
                {t("Cancel proposal", "Hủy đề xuất")}
              </Button>
              {warning ? (
                <Button size="sm" disabled={pending} onClick={retry}>
                  {t("New preview", "Xem trước lại")}
                </Button>
              ) : (
                <Button size="sm" disabled={pending} onClick={() => setOpen(true)}>
                  {t("Confirm draft", "Xác nhận đơn nháp")}
                </Button>
              )}
            </div>
          )}
        </>
      )}
      {status === "CONFIRMED" && (
        <Link className="row link" href={"/purchase-orders/" + order.id}>
          {t("View order", "Xem đơn")} {order.id}
          <ArrowRight size={16} />
        </Link>
      )}
      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title={t("Create a draft purchase order?", "Tạo đơn mua hàng nháp?")}
        description={t(
          "This action saves a draft. Submission and approval are separate steps.",
          "Thao tác này lưu đơn nháp. Trình đơn và phê duyệt là hai bước riêng.",
        )}
        footer={
          <>
            <Button disabled={pending} variant="outline" onClick={() => setOpen(false)}>
              {t("Back", "Quay lại")}
            </Button>
            <Button disabled={pending || !!warning} onClick={confirm}>
              {t("Create draft", "Tạo đơn nháp")}
            </Button>
          </>
        }
      >
        {body}
        {warning && (
          <p className="notice danger" role="alert">
            {warning}
          </p>
        )}
      </Modal>
    </section>
  )
}

function Sources({ message }: { message: Message }) {
  const { t, locale } = useApp()
  const labels: Record<string, string> = {
    get_inventory: t("Inventory", "Tồn kho"),
    get_sku: t("SKU details", "Chi tiết SKU"),
    search_catalog: t("Catalog search", "Tìm danh mục"),
    get_purchase_status: t("Order status", "Trạng thái đơn"),
    get_receipt_status: t("Receipt status", "Trạng thái phiếu nhận"),
    get_invoice_exceptions: t("Invoice status", "Trạng thái hóa đơn"),
    get_document_status: t("Document status", "Trạng thái tài liệu"),
    compare_offers: t("Offer comparison", "So sánh báo giá"),
    preview_purchase_draft: t("Draft preview", "Xem trước đơn nháp"),
  }
  return (
    <div className="stack">
      <div className="row">
        <BookOpen size={17} />
        <h3>{t("Sources & tools", "Nguồn và công cụ")}</h3>
      </div>
      {message.time && (
        <p className="small muted">
          {new Intl.DateTimeFormat(locale === "vi" ? "vi-VN" : "en-GB", {
            dateStyle: "short",
            timeStyle: "medium",
            timeZone: "Asia/Ho_Chi_Minh",
          }).format(new Date(message.time))}{" "}
          · UTC+7
        </p>
      )}
      {message.tools.map((tool) => (
        <div className="row ins-tool" key={tool}>
          <CheckCircle2 size={15} />
          <div>
            {labels[tool]}
            <div className="small muted">{tool}</div>
          </div>
        </div>
      ))}
      {!message.tools.length && <p className="muted">{t("No tools called.", "Không sử dụng công cụ.")}</p>}
      {message.links.map((l) => (
        <Link key={l.href} className="link" href={l.href}>
          {l.label}
        </Link>
      ))}
    </div>
  )
}
function Suggestions({ pick }: { pick: (q: string) => void }) {
  const { w, t, actor, can } = useApp()
  const offer = w.offers.find((o) => w.products.some((p) => p.active && p.id === o.sku))
  const sku = offer?.sku ?? w.products.find((p) => p.active)?.id
  const qty = offer ? Math.min(offer.available, Math.max(offer.moq, 20)) : 0
  const suggestions = [
    sku && t("Find SKU ", "Tìm SKU ") + sku,
    sku && allowed(actor, "/inventory") && t("Check stock for ", "Xem tồn kho ") + sku,
    offer && qty && t("Compare offers for ", "So sánh báo giá ") + qty + t(" packs of ", " hộp ") + sku,
    can("Buyer") &&
      offer &&
      qty &&
      t("Draft an order for ", "Tạo đơn nháp ") + qty + t(" packs of ", " hộp ") + sku + " · " + offer.id,
    allowed(actor, "/documents") && w.documents[0] && t("Check document ", "Tra cứu tài liệu ") + w.documents[0].id,
  ]
  return (
    <div className="ins-suggestions stack">
      <div className="ins-orb">
        <Sparkles size={26} />
      </div>
      <h2>{t("What would you like to look up?", "Bạn muốn tra cứu gì?")}</h2>
      <p className="muted">
        {t(
          "Enter a product name or record ID. Include the pack count to compare offers.",
          "Nhập tên sản phẩm hoặc mã hồ sơ. Thêm số hộp để so sánh báo giá.",
        )}
      </p>
      {suggestions.map((q) =>
        q ? (
          <button type="button" key={q} className="ins-prompt" onClick={() => pick(q)}>
            <span>{q}</span>
            <ArrowRight size={16} />
          </button>
        ) : null,
      )}
    </div>
  )
}
function Conversation({ thread }: { thread?: Thread }) {
  const { t, pending, act, go, locale } = useApp()
  const [text, setText] = useState("")
  const [selected, select] = useState<number>()
  const [drawer, setDrawer] = useState(false)
  const [failed, setFailed] = useState(false)
  const feed = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const messages = thread?.messages ?? []
  const focused = messages[selected ?? messages.length - 1]
  useEffect(() => {
    const panel = feed.current
    if (panel) panel.scrollTop = panel.scrollHeight
  }, [messages.length])
  function pick(q: string) {
    setText(q)
    input.current?.focus()
  }
  async function ask(q: string) {
    if (!q.trim() || pending) return
    setFailed(false)
    const result = await act("insights.ask", { q, thread: thread?.id, locale })
    if (!result) {
      setFailed(true)
      setText(q)
      return
    }
    setText("")
    select(undefined)
    if (!thread && result.href) go(result.href)
  }
  return (
    <>
      <div className="ins-conversation">
        <div
          className="ins-feed"
          tabIndex={0}
          role="log"
          aria-label={t("Conversation", "Cuộc trò chuyện")}
          ref={feed}
          aria-live="polite"
        >
          {!thread && <Suggestions pick={pick} />}
          {messages.map((m, i) => (
            <div className="ins-turn" key={i}>
              <p className="ins-question">{m.q}</p>
              <div className="between">
                <span className="row">
                  <Sparkles className="ins-spark" size={16} />
                  <strong>Copilot</strong>
                </span>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    select(i)
                    if (window.matchMedia("(max-width: 1279px)").matches) setDrawer(true)
                  }}
                >
                  <BookOpen />
                  {t("Sources", "Nguồn")} ({m.links.length})
                </Button>
              </div>
              <div className="ins-answer">
                {m.answer.split("\n").map((line, j) => (
                  <p key={j}>{line}</p>
                ))}
              </div>
              {!!m.links.length && (
                <div className="row">
                  {m.links.map((l) => (
                    <Link className="ins-cite" href={l.href} key={l.href}>
                      {l.label}
                    </Link>
                  ))}
                </div>
              )}
              {m.proposal && thread && (
                <Proposal proposal={m.proposal} thread={thread.id} index={i} retry={() => ask(m.q)} />
              )}
            </div>
          ))}
        </div>
        <form
          className="ins-composer"
          onSubmit={(e) => {
            e.preventDefault()
            ask(text)
          }}
        >
          {failed && (
            <p className="notice danger" role="alert">
              {t(
                "Your question was not completed. Check your access or retry.",
                "Chưa thể hoàn tất yêu cầu. Kiểm tra quyền hoặc thử lại.",
              )}
            </p>
          )}
          <div className="ins-input">
            <textarea
              ref={input}
              value={text}
              disabled={pending}
              maxLength={1000}
              rows={2}
              aria-label={t("Ask copilot", "Hỏi trợ lý")}
              placeholder={t("Ask about a SKU, order or offer…", "Hỏi về SKU, đơn hàng hoặc báo giá…")}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault()
                  ask(text)
                }
              }}
            />
            <Button
              size="icon"
              type="submit"
              disabled={pending || !text.trim()}
              aria-label={t("Send question", "Gửi câu hỏi")}
            >
              <ArrowUp />
            </Button>
          </div>
          <span className="muted small" role="status">
            {pending
              ? t("Processing…", "Đang xử lý…")
              : t(
                  "Local lookup only. Check the source before acting.",
                  "Tra cứu cục bộ. Kiểm tra nguồn trước khi thao tác.",
                )}
          </span>
        </form>
      </div>
      {focused && (
        <>
          <aside className="ins-evidence">
            <Sources message={focused} />
          </aside>
          <Modal open={drawer} onClose={() => setDrawer(false)} title={t("Response details", "Chi tiết phản hồi")}>
            <Sources message={focused} />
          </Modal>
        </>
      )}
    </>
  )
}
export function Copilot() {
  const { w, actor, path, t } = useApp()
  const conversations = w.threads.filter((h) => h.owner === actor.id)
  const threadId = path.split("/")[2]
  const thread = conversations.find((h) => h.id === threadId)
  return (
    <>
      <PageHeader
        title={t("Procurement copilot", "Trợ lý mua hàng")}
        subtitle={t(
          "Simulation with local rules and workspace data. No external AI provider.",
          "Mô phỏng bằng quy tắc cục bộ và dữ liệu của tổ chức. Không kết nối dịch vụ AI bên ngoài.",
        )}
      >
        <Badge tone="ai">
          <Sparkles size={14} /> {t("Local mode", "Chế độ cục bộ")}
        </Badge>
      </PageHeader>
      <div className={"ins-chat" + (thread ? " ins-active" : "")}>
        <nav aria-label={t("Conversations", "Cuộc trò chuyện")} className="ins-threads">
          <Button asChild variant="outline">
            <Link href="/copilot">
              <Plus />
              {t("New chat", "Trò chuyện mới")}
            </Link>
          </Button>
          {conversations.map((h) => (
            <Link
              className="ins-thread"
              key={h.id}
              href={"/copilot/" + h.id}
              aria-current={h === thread ? "page" : undefined}
            >
              <MessageSquare size={15} />
              <span>{h.title}</span>
            </Link>
          ))}
          {!conversations.length && (
            <p className="muted small">
              {t("Your questions will appear here.", "Câu hỏi của bạn sẽ xuất hiện tại đây.")}
            </p>
          )}
        </nav>
        {threadId && !thread ? (
          <Empty title={t("Conversation unavailable", "Không tìm thấy cuộc trò chuyện")} />
        ) : (
          <Conversation key={threadId ?? "new"} thread={thread} />
        )}
      </div>
    </>
  )
}
