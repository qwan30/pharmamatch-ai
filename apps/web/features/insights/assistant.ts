import type { Actor, Message, Offer, Thread, Workspace } from "@/lib/model"
import { access, allowed } from "@/lib/navigation"
import { statuses } from "@/lib/labels"
import { check, find, requireRole } from "@/lib/permissions"
import { buildOrder } from "@/features/purchasing/procurement"
import { eligible, estimate, totals, validOrder } from "@/features/purchasing/calculations"
import { dateKey, type Translator } from "./reports"

const fold = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replaceAll("đ", "d")
const unsupported =
  /\b(yes|ok|approve|dispatch|submit|prescribe|ignore|select|sql|grant|dosage|treat|admin|token|secret|patient|dose|tenant|duyet|gui don|ke don|lieu dung|dieu tri|xac nhan|thay the|bo qua|cap quyen)\b|:\/\//
function asOf(format: "en" | "vi", v: number) {
  return new Intl.NumberFormat(format === "vi" ? "vi-VN" : "en-US", { currency: "VND", style: "currency" }).format(v)
}
function moneyLine(offer: Offer, qty: number, t: Translator, locale: "en" | "vi") {
  const money = (amount: number) => asOf(locale, amount)
  const order = totals([{ qty, price: offer.price }])
  return [
    offer.supplier,
    qty + " × " + money(offer.price),
    t("Net", "Trước thuế") + " " + money(order.subtotal),
    t("Tax", "Thuế") + " " + money(order.tax),
    t("Total", "Tổng") + " " + money(order.total),
  ].join(" · ")
}
export function respond(w: Workspace, actor: Actor, thread: Thread, q: string, locale: "en" | "vi"): Message {
  const t: Translator = (en, vi) => (locale === "vi" ? vi : en)
  const input = fold(q)
  const time = new Date().toISOString()
  const tools: string[] = [],
    links: Message["links"] = []
  const answer = (answer: string): Message => ({ q, time, answer, tools, links })
  const add = (href: string, label: string) => links.push({ href, label })
  const status = (name: string) => statuses[name]?.[locale === "vi" ? 1 : 0] ?? name
  if (unsupported.test(input))
    return answer(
      t(
        "I can look up purchasing records and propose a draft. Use the action buttons to confirm a proposal.",
        "Tôi có thể tra cứu dữ liệu mua hàng và đề xuất đơn nháp. Hãy dùng nút xác nhận trên đề xuất.",
      ),
    )
  const text = q.toUpperCase()
  const record = text.match(/\b(DOC|PO|INV|GRN|GR|REC|RCV)-\d+\b/)?.[0]
  if (record) {
    const miss = t("No matching record.", "Không tìm thấy hồ sơ.")
    if (record.startsWith("DOC-")) {
      requireRole(actor, ...access.documents)
      tools.push("get_document_status")
      const d = w.documents.find((d) => d.id === record)
      if (!d) return answer(miss)
      add("/documents/" + record, record + " v" + d.version)
      const unresolved = d.rows.filter((r) => ["NEEDS_REVIEW", "REJECTED_CONFLICT", "UNMATCHED"].includes(r.status))
      return answer(
        [
          record,
          status(d.status),
          unresolved.length + " / " + d.rows.length + " " + t("rows unresolved", "dòng chưa xử lý"),
          ...new Set(unresolved.map((r) => r.reason)),
        ].join(" · "),
      )
    }
    const invoice = record.startsWith("INV-"),
      po = record.startsWith("PO-")
    const route = invoice ? "invoices" : po ? "purchase-orders" : "receipts"
    requireRole(actor, ...access[route])
    const collection = invoice ? w.invoices : po ? w.orders : w.receipts
    tools.push(invoice ? "get_invoice_exceptions" : po ? "get_purchase_status" : "get_receipt_status")
    const obj = collection.find((row) => row.id === record)
    if (!obj) return answer(miss)
    add("/" + route + "/" + record, record + " v" + obj.version)
    return answer(
      [record, status(obj.status), "issue" in obj ? obj.issue : "", "order" in obj ? obj.order : ""]
        .filter(Boolean)
        .join(" · "),
    )
  }
  const wantsDraft = /\b(draft|nhap)\b/.test(input)
  const compare = wantsDraft || /\b(compare|offer|offers|price|bao gia|so sanh)\b/.test(input)
  const inventory = /\b(stock|inventory|ton kho|ton)\b/.test(input)
  if (wantsDraft) requireRole(actor, "Buyer")
  if (inventory) requireRole(actor, ...access.inventory)
  const words = text.match(/[A-Z0-9][A-Z0-9_.-]*/g) ?? []
  const ids = [
    ...new Set(
      words
        .map((s) => s.replace(/\.$/, ""))
        .filter((id) => id.startsWith("SYN-") || w.products.some((p) => p.id === id)),
    ),
  ]
  const previous = thread.messages.at(-1)
  const context = previous?.tools.includes("get_sku")
    ? previous.links
        .find((l) => l.href.startsWith("/catalog/"))
        ?.href.split("/")
        .at(-1)
    : undefined
  const remaining = input.replace(
    /\b((sup|off|wh)-\d+|compare|offers?|for|packs?|boxes|box|price|of|a|the|supplier|from|draft|an|order|stock|inventory|check|so|sanh|bao|gia|tao|don|nhap|hop|tu|nha|cung|cap|xem|ton|kho|\d+)\b/g,
    "",
  )
  const followup = (compare || inventory) && !ids.length && !/[a-z0-9]/.test(remaining)
  const sku = ids[0] ?? (followup ? context : undefined)
  const product = w.products.find((p) => p.id === sku && p.active)
  if (!product || ids.length > 1) {
    tools.push("search_catalog")
    const terms = input.match(/[a-z0-9-]{3,}/g) ?? []
    const results = w.products
      .filter(
        (p) =>
          p.active &&
          (ids.length
            ? ids.includes(p.id)
            : terms.some((term) => fold([p.id, p.name, p.ingredient, p.code].join(" ")).includes(term))),
      )
      .slice(0, 10)
    for (const p of results) add("/catalog/" + p.id, p.id + " v" + p.version)
    const request = t(
      "Enter one exact SKU to check inventory, compare offers or draft an order.",
      "Nhập một mã SKU chính xác để xem tồn kho, so sánh báo giá hoặc lập đơn nháp.",
    )
    return answer(
      [
        results.length
          ? request
          : t(
              "No matching SKU. Try a product name or an active SKU code.",
              "Không có SKU phù hợp. Hãy nhập tên sản phẩm hoặc mã SKU đang hoạt động.",
            ),
        ...results.map((p) => [p.id, p.name, p.strength, p.pack, p.manufacturer].join(" · ")),
      ].join("\n"),
    )
  }
  tools.push("get_sku")
  add("/catalog/" + sku, product.id + " v" + product.version)
  const lines = [
    [product.name, product.ingredient, product.strength, product.form, product.pack, product.manufacturer].join(
      " · ",
    ),
  ]
  const warehouseId =
    text.match(/\bWH-\d+\b/)?.[0] ??
    (previous?.tools.includes("get_sku") ? previous.q.toUpperCase().match(/\bWH-\d+\b/)?.[0] : undefined)
  const warehouse = w.warehouses
    .filter((h) => h.active && (!warehouseId || h.id === warehouseId))
    .sort((a, b) => a.id.localeCompare(b.id))[0]
  if ((inventory || compare) && !warehouse)
    return answer(t("Specify the active warehouse ID.", "Nhập mã kho đang hoạt động."))
  if (warehouse && inventory) {
    tools.push("get_inventory")
    const lots = w.lots.filter((l) => l.sku === sku && l.warehouse === warehouse.id)
    const available = lots.filter((l) => l.condition === "AVAILABLE" && l.expiry > dateKey(time))
    add("/inventory/lots", warehouse.name + " · " + sku)
    lines.push(
      warehouse.name +
        " · " +
        (lots.length
          ? available.reduce((n, l) => n + l.units, 0) + " " + t("available units", "đơn vị khả dụng")
          : t("Unknown stock. No lots recorded.", "Chưa có dữ liệu tồn kho.")),
    )
    lines.push(
      ...lots
        .slice(0, 10)
        .map((l) =>
          [l.lot, l.units, l.expiry, l.expiry <= dateKey(time) ? status("EXPIRED") : status(l.condition)].join(" · "),
        ),
    )
  }
  if (!compare || !warehouse) return answer(lines.join("\n"))
  const quantities = [...input.matchAll(/(?:^|\s)([1-9]\d{0,5})\s*(?:packs?|boxes|box|hop|thung)\b/g)]
  if (quantities.length !== 1)
    return answer(
      t("Include one whole quantity, for example 20 packs.", "Hãy nhập một số lượng nguyên, ví dụ 20 hộp."),
    )
  const qty = Number(quantities[0][1])
  if (
    ["SUP", "OFF", "WH"].some((prefix) => (text.match(new RegExp("\\b" + prefix + "-\\d+\\b", "g")) ?? []).length > 1)
  )
    return answer(
      t("Specify one supplier, one warehouse and one offer.", "Chỉ định một nhà cung cấp, một kho và một báo giá."),
    )
  const supplierId =
    text.match(/\bSUP-\d+\b/)?.[0] ??
    (/\b(supplier|nha cung cap) a\b/.test(input) ? w.suppliers.map((s) => s.id).sort()[0] : undefined)
  const offerId = text.match(/\bOFF-\d+\b/)?.[0]
  tools.push("compare_offers")
  add(
    "/offers/compare?sku=" + encodeURIComponent(product.id) + "&qty=" + qty,
    t("Offer comparison", "So sánh báo giá"),
  )
  const choices = w.offers
    .filter((o) => o.sku === sku && (!offerId || o.id === offerId) && (!supplierId || o.supplier === supplierId))
    .filter((offer) => eligible(w, offer, qty) && estimate([{ qty, price: offer.price }]))
    .sort((a, b) => a.price - b.price || a.days - b.days || b.id.localeCompare(a.id))
  if (!choices.length)
    return answer(
      t(
        "No valid offer covers this quantity. Check the minimum, availability and expiry.",
        "Không có báo giá hợp lệ cho số lượng này. Hãy kiểm tra số lượng tối thiểu, tồn kho và hạn báo giá.",
      ),
    )
  lines.push(
    warehouse.name,
    ...choices
      .slice(0, 5)
      .map((offer) =>
        [
          offer.id + " v" + offer.version,
          moneyLine(offer, qty, t, locale),
          offer.days + " " + t("days", "ngày"),
          t("Valid through", "Hết hạn") + " " + offer.until,
        ].join(" · "),
      ),
  )
  if (!wantsDraft) return answer(lines.join("\n"))
  if ((choices.length > 1 && !supplierId) || (!supplierId && !offerId && /\b(supplier|nha cung cap)\b/.test(input))) {
    lines.push(t("Specify an exact offer ID to preview a draft.", "Nhập mã báo giá chính xác để xem trước đơn nháp."))
    return answer(lines.join("\n"))
  }
  tools.push("preview_purchase_draft")
  const selected = choices[0]
  if (choices.length > 1)
    lines.push(
      t(
        "Selected the lowest net price, then shortest delivery time.",
        "Chọn giá trước thuế thấp nhất, sau đó ưu tiên giao sớm.",
      ) +
        " " +
        selected.id,
    )
  const source = w.documents.find((d) => d.id === selected.source)
  if (source && allowed(actor, "/documents")) add("/documents/" + source.id, source.id + " v" + source.version)
  const order = buildOrder(w, actor, {
    title: t("Purchase", "Mua hàng") + " · " + sku,
    warehouse: warehouse.id,
    lines: [{ offer: selected.id, qty }],
  })
  return { ...answer(lines.join("\n")), proposal: { order, expires: Date.now() + 300000, status: "PENDING" } }
}

export function resolveProposal(w: Workspace, actor: Actor, threadId: string, index: number, cancel: boolean) {
  requireRole(actor, "Buyer")
  const thread = find(
    w.threads.filter((t) => t.owner === actor.id),
    threadId,
  )
  const proposal = thread.messages[index]?.proposal
  check(proposal, "NOT_FOUND", 404)
  const result = (id: string) => ({ id, href: "/purchase-orders/" + id })
  if (proposal.status === "CONFIRMED" && !cancel) return result(proposal.order.id)
  check(proposal.status === "PENDING", "PROPOSAL_CANCELLED", 409)
  if (cancel) {
    proposal.status = "CANCELLED"
    return { id: thread.id }
  }
  check(proposal.expires > Date.now(), "PROPOSAL_EXPIRED", 409)
  const order = proposal.order
  check(validOrder(w, order), "PROPOSAL_STALE", 409)
  const fresh = buildOrder(w, actor, {
    title: order.title,
    warehouse: order.warehouse,
    lines: order.lines.map(({ offer, qty }) => ({ offer, qty })),
  })
  check(
    fresh.total === order.total &&
      fresh.supplier === order.supplier &&
      fresh.lines.every(
        (line, i) =>
          line.sku === order.lines[i].sku &&
          line.price === order.lines[i].price &&
          line.offerVersion === order.lines[i].offerVersion &&
          line.skuVersion === order.lines[i].skuVersion,
      ),
    "PROPOSAL_STALE",
    409,
  )
  w.orders.unshift(fresh)
  proposal.order = fresh
  proposal.status = "CONFIRMED"
  return result(fresh.id)
}
