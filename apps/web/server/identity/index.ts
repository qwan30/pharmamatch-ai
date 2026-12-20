import { z } from "zod"
import type { NextRequest } from "next/server"
import type { Action } from "@/lib/model"
import { check, DomainError } from "@/lib/permissions"
import { json, failure } from "@/server/transport"
import { administer, createOrganization } from "./foundation"
import { settings } from "./config"
import { view, selectOrg, writeWarehouse } from "./core"
import { lookup, refresh, invalidate, persist, revoke, clearCookie } from "./session"
export { configured } from "./config"

const guest = {
  session: { demo: false, actor: null, tenant: "", csrf: "", profiles: [], orgs: [] },
  data: null,
}
async function serve(req: NextRequest, input?: Action) {
  const cfg = settings(req)
  const session = lookup(req, cfg)
  if (!session) return input ? failure(new DomainError("SESSION", 401)) : json(guest)
  if (input) {
    check(
      req.headers.get("origin") === cfg.origin &&
        req.headers.get("x-csrf-token") === session.csrf &&
        req.headers.get("x-tenant") === session.tenant,
      "FORBIDDEN",
      403,
    )
    if (session.busy) throw new DomainError("STALE", 409)
    session.busy = true
  }
  try {
    if (input?.action === "logout") {
      invalidate(req, cfg)
      await revoke(cfg, session)
      return clearCookie(json({ ...guest, result: {} }), cfg)
    }
    await refresh(cfg, session)
    if (!input) {
      if (lookup(req, cfg) !== session || session.expires <= Date.now()) return json(guest)
      const data = await view(cfg, session)
      if (lookup(req, cfg) !== session || session.expires <= Date.now()) return json(guest)
      return json(data)
    }
    const key = req.headers.get("idempotency-key")
    check(key && /^[a-zA-Z0-9._:-]{1,128}$/.test(key), "PRECONDITION", 428)
    if (input.action.startsWith("foundation.")) {
      const { change } = z
        .strictObject({ change: z.record(z.string(), z.unknown()).optional() })
        .parse(input.payload)
      const panel = await administer(cfg, session, input.action, change, key)
      if (change && panel.settings) return json({ ...(await view(cfg, session)), result: { panel } })
      return json({ result: { panel } })
    }
    if (input.action === "select" || input.action === "organization.create") {
      const choice =
        input.action === "select" ? input.payload : await createOrganization(cfg, session, input.payload, key)
      const { portal, ...changed } = await selectOrg(cfg, session, choice, key)
      const response = json({ result: { id: changed.tenant, portal } })
      return persist(req, response, cfg, { ...changed, busy: false })
    }
    check(input.action === "settings.warehouse", "FORBIDDEN", 403)
    const id = await writeWarehouse(cfg, session, input.payload, key)
    return json({ ...(await view(cfg, session)), result: { id } })
  } catch (error) {
    if (error instanceof DomainError && error.code === "SESSION") {
      const expired = input ? failure(error) : json(guest)
      if (lookup(req, cfg) !== session) return expired
      invalidate(req, cfg)
      return clearCookie(expired, cfg)
    }
    throw error
  } finally {
    if (input) session.busy = false
  }
}
export function serviceView(req: NextRequest): Promise<Response> {
  return serve(req).catch(failure)
}
export function serviceAction(req: NextRequest, input: Action): Promise<Response> {
  return serve(req, input).catch(failure)
}
