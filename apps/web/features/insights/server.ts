import { z } from "zod"
import type { Handler, Thread } from "@/lib/model"
import { access } from "@/lib/navigation"
import { check, DomainError, find, nextId, requireRole } from "@/lib/permissions"
import { respond, resolveProposal } from "./assistant"
import { csv, views } from "./reports"
import { evaluate } from "./run-evaluation"

const id = z.string().trim().min(1).max(100)
const locale = z.enum(["vi", "en"])
const date = z.union([z.literal(""), z.iso.date()])
const report = z.strictObject({
  view: z.enum(views),
  from: date,
  to: date,
  warehouse: z.string().max(100),
  supplier: z.string().max(100),
  status: z.string().max(100),
  locale: locale.default("en"),
})
const ask = z.strictObject({ q: z.string().trim().min(1).max(1000), thread: id.optional(), locale })
const proposal = z.strictObject({ thread: id, index: z.int().nonnegative() })

export const handle: Handler = (w, actor, action, payload) => {
  switch (action) {
    case "insights.ask": {
      requireRole(actor, ...access.copilot)
      const input = ask.parse(payload)
      const thread: Thread = input.thread
        ? find(
            w.threads.filter((t) => t.owner === actor.id),
            input.thread,
          )
        : { id: nextId("CHAT", w.threads), owner: actor.id, title: input.q.slice(0, 72), messages: [] }
      const message = respond(w, actor, thread, input.q, input.locale)
      thread.messages.push(message)
      w.threads = [thread, ...w.threads.filter((t) => t.id !== thread.id)]
      return { id: thread.id, href: "/copilot/" + thread.id }
    }
    case "insights.confirm":
    case "insights.cancel": {
      const input = proposal.parse(payload)
      return resolveProposal(w, actor, input.thread, input.index, action === "insights.cancel")
    }
    case "insights.evaluate": {
      requireRole(actor, "Admin")
      z.strictObject({}).parse(payload)
      const run = evaluate(nextId("EVAL", w.evaluations ?? []))
      w.evaluations = [run, ...(w.evaluations ?? [])]
      return { id: run.id }
    }
    case "insights.export": {
      requireRole(actor, ...access.reports)
      const input = report.parse(payload)
      check(!input.to || input.from <= input.to, "REPORT_DATES")
      return { id: input.view, csv: csv(w, input, input.locale) }
    }
    default:
      throw new DomainError("NOT_FOUND", 404)
  }
}
export const errors: Record<string, [string, string]> = {
  PROPOSAL_CANCELLED: ["That proposal is closed.", "Đề xuất này đã đóng."],
  PROPOSAL_STALE: [
    "Terms changed. Request a fresh preview.",
    "Điều kiện đã thay đổi. Hãy yêu cầu bản xem trước mới.",
  ],
  PROPOSAL_EXPIRED: [
    "Proposal expired. Request a fresh preview.",
    "Đề xuất đã hết hạn. Hãy yêu cầu bản xem trước mới.",
  ],
  REPORT_DATES: ["End date must follow start date.", "Ngày kết thúc phải từ ngày bắt đầu trở đi."],
}
