import * as oidc from "openid-client"
import { randomBytes, randomUUID } from "node:crypto"
import type { NextRequest } from "next/server"
import { check } from "@/lib/permissions"

export function configured() {
  return Boolean(process.env.PHARMAMATCH_AUTH)
}

function address(input: string | undefined, issuer = false) {
  const url = new URL(input ?? "")
  const local = ["127.0.0.1", "localhost", "[::1]"].includes(url.hostname)
  check(url.protocol === "https:" || (url.protocol === "http:" && local), "UNAVAILABLE", 503)
  check(
    !url.username && !url.password && !url.search && !url.hash && (issuer || url.pathname === "/"),
    "UNAVAILABLE",
    503,
  )
  return url
}

export function settings(req: NextRequest) {
  check(process.env.PHARMAMATCH_AUTH === "oidc" && process.env.PHARMAMATCH_DEMO !== "1", "UNAVAILABLE", 503)
  const origin = address(process.env.PHARMAMATCH_ORIGIN).origin
  const api = address(process.env.PHARMAMATCH_CORE_ORIGIN).origin
  const issuer = address(process.env.PHARMAMATCH_OIDC_ISSUER, true)
  const client = process.env.PHARMAMATCH_OIDC_CLIENT_ID
  check(client, "UNAVAILABLE", 503)
  check(req.headers.get("host") === new URL(origin).host, "FORBIDDEN", 403)
  const secure = origin.startsWith("https:")
  check(!secure || (issuer.protocol === "https:" && api.startsWith("https:")), "UNAVAILABLE", 503)
  return {
    requestId: randomUUID(),
    traceId: randomBytes(16).toString("hex"),
    origin,
    api,
    issuer,
    client,
    secure,
    cookie: secure ? "__Host-pm-service" : "pm-service",
    callback: origin + "/api/auth/callback",
  }
}
export type Settings = ReturnType<typeof settings>

export async function discover({ issuer, client }: Settings) {
  const secret = process.env.PHARMAMATCH_OIDC_CLIENT_SECRET
  const checks = [oidc.enableNonRepudiationChecks]
  if (issuer.protocol === "http:") checks.push(oidc.allowInsecureRequests)
  const config = await oidc.discovery(
    issuer,
    client,
    undefined,
    secret ? oidc.ClientSecretBasic(secret) : oidc.None(),
    {
      execute: checks,
      timeout: 6,
      [oidc.customFetch]: async (url, init) => {
        check(new URL(url).origin === issuer.origin, "UNAVAILABLE", 503)
        const body = init.body instanceof Uint8Array ? Uint8Array.from(init.body) : init.body
        return fetch(url, { ...init, body, redirect: "error", cache: "no-store" })
      },
    },
  )
  const endpoint = config.serverMetadata().authorization_endpoint
  check(endpoint && new URL(endpoint).origin === issuer.origin, "UNAVAILABLE", 503)
  return config
}
