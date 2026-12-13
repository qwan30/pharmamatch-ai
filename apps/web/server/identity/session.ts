import { randomUUID } from "node:crypto"
import * as oidc from "openid-client"
import { NextResponse, type NextRequest } from "next/server"
import { check, DomainError } from "@/lib/permissions"
import { settings, discover, type Settings } from "./config"

type Pending = { expires: number; state: string; nonce: string; verifier: string }
type Login = {
  expires: number
  tenant: string
  csrf: string
  subject: string
  actorId?: string
  access: string
  refresh?: string
  renewAt: number
  busy?: boolean
  renewing?: Promise<void>
}
type Cache = { pending: Map<string, Pending>; logins: Map<string, Login> }
const globalCache = globalThis as typeof globalThis & { pmIdentity?: Cache }
const cache = (globalCache.pmIdentity ??= { pending: new Map(), logins: new Map() })
const maxAge = 3600

function prune() {
  const now = Date.now()
  for (const [k, v] of cache.pending) if (v.expires <= now) cache.pending.delete(k)
  for (const [k, v] of cache.logins) if (v.expires <= now) cache.logins.delete(k)
}
function setCookie(res: NextResponse, cfg: Settings, suffix: string, value: string, age: number) {
  res.headers.set("cache-control", "private, no-store")
  res.cookies.set(cfg.cookie + suffix, value, {
    httpOnly: true,
    secure: cfg.secure,
    sameSite: "lax",
    path: "/",
    maxAge: age,
  })
  return res
}
function loginError(cfg: Settings) {
  const res = NextResponse.redirect(cfg.origin + "/login?error=oidc", 303)
  return setCookie(res, cfg, "-flow", "", 0)
}
export function clearCookie(res: NextResponse, cfg: Settings) {
  return setCookie(res, cfg, "", "", 0)
}
export function invalidate(req: NextRequest, cfg: Settings) {
  const id = req.cookies.get(cfg.cookie)?.value ?? ""
  const login = cache.logins.get(id)
  if (login) login.expires = 0
  cache.logins.delete(id)
}
export function persist(req: NextRequest, res: NextResponse, cfg: Settings, login: Login) {
  const sid = randomUUID()
  invalidate(req, cfg)
  cache.logins.set(sid, login)
  return setCookie(res, cfg, "", sid, Math.max(0, Math.floor((login.expires - Date.now()) / 1000)))
}
export function lookup(req: NextRequest, cfg: Settings) {
  prune()
  return cache.logins.get(req.cookies.get(cfg.cookie)?.value ?? "")
}
export type ServiceLogin = Login

export async function begin(req: NextRequest) {
  const cfg = settings(req)
  prune()
  if (cache.pending.size >= 256) return new NextResponse(null, { status: 429 })
  try {
    const config = await discover(cfg)
    const state = oidc.randomState(),
      nonce = oidc.randomNonce(),
      verifier = oidc.randomPKCECodeVerifier()
    const code_challenge = await oidc.calculatePKCECodeChallenge(verifier)
    const target = oidc.buildAuthorizationUrl(config, {
      redirect_uri: cfg.callback,
      scope: "openid profile",
      response_type: "code",
      state,
      nonce,
      code_challenge,
      code_challenge_method: "S256",
    })
    const id = randomUUID()
    cache.pending.set(id, { expires: Date.now() + 300000, state, nonce, verifier })
    return setCookie(NextResponse.redirect(target, 303), cfg, "-flow", id, 300)
  } catch {
    return loginError(cfg)
  }
}

export async function finish(req: NextRequest) {
  const cfg = settings(req)
  prune()
  const id = req.cookies.get(cfg.cookie + "-flow")?.value ?? ""
  const flow = cache.pending.get(id)
  cache.pending.delete(id)
  if (!flow || cache.logins.size >= 256) return loginError(cfg)
  try {
    const config = await discover(cfg)
    const response = await oidc.authorizationCodeGrant(config, new URL(cfg.callback + req.nextUrl.search), {
      expectedState: flow.state,
      expectedNonce: flow.nonce,
      pkceCodeVerifier: flow.verifier,
      idTokenExpected: true,
    })
    const claims = response.claims()
    check(claims?.sub && response.token_type.toLowerCase() === "bearer", "SESSION", 401)
    const now = Date.now()
    const session: Login = {
      tenant: "",
      csrf: randomUUID(),
      subject: claims.sub,
      access: response.access_token,
      refresh: response.refresh_token,
      renewAt: now + 1000 * (response.expires_in ?? 60),
      expires: now + maxAge * 1000,
    }
    const res = NextResponse.redirect(cfg.origin + "/select-organization", 303)
    setCookie(res, cfg, "-flow", "", 0)
    return persist(req, res, cfg, session)
  } catch {
    return loginError(cfg)
  }
}

export async function refresh(cfg: Settings, login: Login) {
  if (login.renewAt > Date.now() + 15000) return
  login.renewing ??= renew(cfg, login).finally(() => {
    delete login.renewing
  })
  await login.renewing
}

async function renew(cfg: Settings, login: Login) {
  check(login.refresh, "SESSION", 401)
  try {
    const config = await discover(cfg)
    const tokens = await oidc.refreshTokenGrant(config, login.refresh)
    const claims = tokens.claims()
    check(!claims || claims.sub === login.subject, "SESSION", 401)
    check(tokens.token_type.toLowerCase() === "bearer", "SESSION", 401)
    login.access = tokens.access_token
    login.refresh = tokens.refresh_token ?? login.refresh
    login.renewAt = Date.now() + 1000 * (tokens.expires_in ?? 60)
  } catch {
    throw new DomainError("SESSION", 401)
  }
}

export async function revoke(cfg: Settings, login: Login) {
  try {
    const config = await discover(cfg)
    if (config.serverMetadata().revocation_endpoint)
      await oidc.tokenRevocation(config, login.refresh ?? login.access)
  } catch {
    console.warn("OIDC session ended locally. Provider revocation unavailable.")
  }
}
