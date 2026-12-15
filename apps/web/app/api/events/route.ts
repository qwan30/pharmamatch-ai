import { randomBytes } from "node:crypto"
import type { NextRequest } from "next/server"
import { z } from "zod"
import { check, DomainError } from "@/lib/permissions"
import { configured } from "@/server/identity"
import { settings } from "@/server/identity/config"
import { profileForTenant } from "@/server/identity/core"
import { clearCookie, invalidate, lookup, refresh } from "@/server/identity/session"
import { revision } from "@/server/store"
import { browserCookie, failure, isLocal } from "@/server/transport"

export const dynamic = "force-dynamic"

async function serviceEvents(req: NextRequest) {
  const cfg = settings(req)
  const login = lookup(req, cfg)
  check(login && login.tenant, "SESSION", 401)
  const tenant = login.tenant
  const params = req.nextUrl.searchParams
  let endpoint = "/api/v1/events"
  if (params.has("thread") || params.has("turn")) {
    const thread = params.get("thread")
    const turn = params.get("turn")
    check(params.get("tenant") === tenant, "FORBIDDEN", 403)
    check(z.uuid().safeParse(thread).success && z.uuid().safeParse(turn).success, "INVALID", 422)
    endpoint = `/api/v1/copilot/threads/${thread}/turns/${turn}/events`
  }
  const upstreamAbort = new AbortController()
  const onAbort = () => upstreamAbort.abort()
  req.signal.addEventListener("abort", onAbort, { once: true })

  try {
    await refresh(cfg, login)
    check(lookup(req, cfg) === login && login.tenant === tenant, "SESSION", 401)

    const headers = new Headers({
      authorization: "Bearer " + login.access,
      "x-organization-id": tenant,
      "x-request-id": cfg.requestId,
      traceparent: "00-" + cfg.traceId + "-" + randomBytes(8).toString("hex") + "-01",
      accept: "text/event-stream",
    })
    const queryLastId = params.get("lastEventId")
    const headerLastId = req.headers.get("last-event-id")
    const lastEventId =
      headerLastId && /^[^\r\n]{1,160}$/.test(headerLastId)
        ? headerLastId
        : queryLastId && /^\d{1,6}$/.test(queryLastId)
          ? queryLastId
          : null
    if (lastEventId) headers.set("last-event-id", lastEventId)

    const response = await fetch(cfg.api + endpoint, {
      method: "GET",
      headers,
      redirect: "error",
      cache: "no-store",
      signal: upstreamAbort.signal,
    })
    if (response.status === 401) throw new DomainError("SESSION", 401)
    if (response.status === 403) {
      await profileForTenant(cfg, login)
      throw new DomainError("FORBIDDEN", 403)
    }
    check(response.ok && response.body, "UNAVAILABLE", 503)

    const reader = response.body.getReader()
    const stream = new ReadableStream<Uint8Array>({
      async pull(controller) {
        if (lookup(req, cfg) !== login || login.tenant !== tenant) {
          upstreamAbort.abort()
          await reader.cancel().catch(() => {})
          controller.close()
          return
        }
        try {
          const { done, value } = await reader.read()
          if (lookup(req, cfg) !== login || login.tenant !== tenant) {
            req.signal.removeEventListener("abort", onAbort)
            upstreamAbort.abort()
            await reader.cancel().catch(() => {})
            controller.close()
            return
          }
          if (done) {
            req.signal.removeEventListener("abort", onAbort)
            controller.close()
            return
          }
          controller.enqueue(value)
        } catch {
          req.signal.removeEventListener("abort", onAbort)
          controller.close()
        }
      },
      async cancel() {
        req.signal.removeEventListener("abort", onAbort)
        upstreamAbort.abort()
        await reader.cancel().catch(() => {})
      },
    })

    return new Response(stream, {
      status: 200,
      headers: {
        "Content-Type": "text/event-stream; charset=utf-8",
        "Cache-Control": "private, no-store",
        "X-Accel-Buffering": "no",
        Vary: "Cookie",
      },
    })
  } catch (error) {
    req.signal.removeEventListener("abort", onAbort)
    upstreamAbort.abort()
    if (error instanceof DomainError && error.code === "SESSION") {
      const expired = failure(new DomainError("SESSION", 401))
      if (lookup(req, cfg) !== login) return expired
      invalidate(req, cfg)
      return clearCookie(expired, cfg)
    }
    throw error
  }
}

export async function GET(req: NextRequest) {
  if (configured()) return serviceEvents(req).catch(failure)

  const id = req.cookies.get(browserCookie)?.value
  if (!id || !isLocal(req)) return new Response(null, { status: 401 })
  let timer: ReturnType<typeof setTimeout>
  let count = 0
  const emitter = new ReadableStream({
    start(controller) {
      const tick = () => {
        const value = revision(id)
        controller.enqueue(new TextEncoder().encode("data: " + JSON.stringify(value) + "\n\n"))
        if (!value || ++count >= 15) controller.close()
        else timer = setTimeout(tick, 4000)
      }
      tick()
    },
    cancel() {
      clearTimeout(timer)
    },
  })
  return new Response(emitter, {
    headers: {
      "Content-Type": "text/event-stream",
      "Cache-Control": "private, no-store",
      "X-Accel-Buffering": "no",
    },
  })
}
