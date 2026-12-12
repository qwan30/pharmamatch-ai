import { createHash, generateKeyPairSync, randomUUID, sign } from "node:crypto"
import { createServer } from "node:http"
import { spawn } from "node:child_process"
import { createRequire } from "node:module"
import { setTimeout as delay } from "node:timers/promises"
import { afterAll, beforeAll, expect, it, vi } from "vitest"
import { NextRequest } from "next/server"
import { GET as login } from "@/app/api/auth/login/route"
import { GET as callback } from "@/app/api/auth/callback/route"
import { configured, serviceAction, serviceView } from "@/server/identity"

const { privateKey, publicKey } = generateKeyPairSync("rsa", { modulusLength: 2048 })
const org = randomUUID(),
  warehouseId = randomUUID(),
  stranger = randomUUID(),
  person = randomUUID()
const warehouse = { id: warehouseId, name: "North", code: "HN1", location: "Hanoi", active: true, version: 2 }
const client = "workspace"
let base = "",
  nonce = "",
  challenge = "",
  access = "",
  refresh = "",
  revoked = false,
  throttled = false,
  refused = false
const visits: { path: string; match?: string; key?: string; requestId: string; trace: string }[] = []
function token() {
  const segment = (data: unknown) => Buffer.from(JSON.stringify(data)).toString("base64url")
  const iat = Math.floor(Date.now() / 1000)
  const signed =
    segment({ alg: "RS256", kid: "primary" }) +
    "." +
    segment({ iss: base, sub: person, aud: client, exp: iat + 240, iat, nonce })
  return signed + "." + sign("RSA-SHA256", Buffer.from(signed), privateKey).toString("base64url")
}
const fixture = createServer(async (req, res) => {
  const body: Buffer[] = []
  for await (const chunk of req) body.push(chunk)
  const form = new URLSearchParams(Buffer.concat(body).toString())
  const url = new URL(req.url!, base)
  const send = (value: unknown, status = 200) => {
    res.writeHead(status, { "content-type": "application/json" })
    res.end(JSON.stringify(value))
  }
  switch (url.pathname) {
    case "/.well-known/openid-configuration":
      return send({
        issuer: base,
        authorization_endpoint: base + "/authorize",
        token_endpoint: base + "/token",
        jwks_uri: base + "/keys",
        revocation_endpoint: base + "/revoke",
        response_types_supported: ["code"],
        subject_types_supported: ["public"],
        id_token_signing_alg_values_supported: ["RS256"],
        code_challenge_methods_supported: ["S256"],
      })
    case "/authorize": {
      nonce = url.searchParams.get("nonce")!
      challenge = url.searchParams.get("code_challenge")!
      if (!nonce || !challenge || url.searchParams.get("code_challenge_method") !== "S256")
        return send({}, 400)
      const target = new URL(url.searchParams.get("redirect_uri")!)
      target.searchParams.set("code", "code")
      target.searchParams.set("state", url.searchParams.get("state")!)
      res.writeHead(302, { location: target.toString() })
      return res.end()
    }
    case "/keys":
      return send({
        keys: [{ ...publicKey.export({ format: "jwk" }), kid: "primary", alg: "RS256", use: "sig" }],
      })
    case "/token": {
      if (form.get("grant_type") === "refresh_token") {
        if (form.get("refresh_token") !== refresh) return send({ error: "invalid_grant" }, 400)
        access = randomUUID()
        return send({ access_token: access, token_type: "Bearer", expires_in: 180 })
      }
      const verifier = form.get("code_verifier") ?? ""
      if (
        !verifier ||
        createHash("sha256").update(verifier).digest("base64url") !== challenge ||
        form.get("code") !== "code"
      )
        return send({ error: "invalid_grant" }, 400)
      access = randomUUID()
      refresh = randomUUID()
      return send({
        access_token: access,
        refresh_token: refresh,
        id_token: token(),
        token_type: "Bearer",
        expires_in: 4,
      })
    }
    case "/revoke":
      revoked = form.get("token") === refresh
      return send({})
  }
  if (req.headers.authorization !== "Bearer " + access) return send({}, 401)
  visits.push({
    requestId: String(req.headers["x-request-id"]),
    trace: String(req.headers.traceparent),
    path: req.method + " " + url.pathname,
    key: String(req.headers["idempotency-key"]),
    match: req.headers["if-match"],
  })
  if (!/^00-[a-f0-9]{32}-[a-f0-9]{16}-01$/.test(String(req.headers.traceparent))) return send({}, 400)
  if (url.pathname === "/api/v1/me")
    return send({
      data: {
        actor: { id: person, name: "Kim" },
        memberships: [
          {
            id: org,
            name: "North pharmacy",
            active: !refused,
            roles: ["Admin"],
            permissions: ["org.manage"],
          },
        ],
      },
    })
  if (url.pathname === "/api/v1/organizations/" + org + "/select") return send({ data: { id: org } })
  if (req.headers["x-organization-id"] !== org || refused) return send({}, 403)
  if (throttled) return send({}, 429)
  if (url.pathname === "/api/v1/warehouses" && req.method === "GET")
    return send({ data: [warehouse], meta: { version: warehouse.version } })
  if (url.pathname === "/api/v1/warehouses/" + warehouse.id && req.method === "PATCH") {
    if (req.headers["if-match"] !== '"' + warehouse.version + '"') return send({}, 409)
    Object.assign(warehouse, JSON.parse(Buffer.concat(body).toString()), { version: warehouse.version + 1 })
    return send({ data: warehouse })
  }
  return send({}, 404)
})
beforeAll(async () => {
  await new Promise<void>((ok) => fixture.listen(0, "127.0.0.1", ok))
  const endpoint = fixture.address()
  if (!endpoint || typeof endpoint === "string") throw new Error("missing loopback fixture")
  base = "http://127.0.0.1:" + endpoint.port
  for (const [key, value] of Object.entries({
    PHARMAMATCH_AUTH: "oidc",
    PHARMAMATCH_ORIGIN: base,
    PHARMAMATCH_CORE_ORIGIN: base,
    PHARMAMATCH_OIDC_ISSUER: base,
    PHARMAMATCH_OIDC_CLIENT_ID: client,
    PHARMAMATCH_OIDC_CLIENT_SECRET: "",
    PHARMAMATCH_DEMO: "0",
  }))
    vi.stubEnv(key, value)
})
afterAll(() => {
  fixture.close()
  vi.unstubAllEnvs()
})
function request(path: string, cookie = "", headers: Record<string, string> = {}) {
  return new NextRequest(new URL(path, base), { headers: { host: new URL(base).host, cookie, ...headers } })
}
const cookieFrom = (r: Response) =>
  r.headers
    .getSetCookie()
    .map((c) => c.split(";")[0])
    .filter((c) => !c.endsWith("="))
    .join("; ")
async function authorize() {
  const start = await login(request("/api/auth/login"))
  expect(start.headers.get("set-cookie")).toMatch(/httponly/i)
  const redirect = await fetch(start.headers.get("location")!, { redirect: "manual" })
  expect(redirect.status).toBe(302)
  return { url: redirect.headers.get("location")!, cookie: cookieFrom(start) }
}
async function authenticate() {
  const { url, cookie } = await authorize()
  const end = await callback(request(url, cookie))
  expect(end.headers.get("location")).toBe(base + "/select-organization")
  return cookieFrom(end)
}
it("rejects an invalid or replayed authorization response", async () => {
  expect(configured()).toBe(true)
  const { url, cookie } = await authorize()
  const wrong = new URL(url)
  wrong.searchParams.set("state", randomUUID())
  const result = await callback(request(wrong.toString(), cookie))
  expect(result.headers.get("location")).toContain("/login?error=oidc")
  const second = await callback(request(url, cookie))
  expect(second.headers.get("location")).toContain("/login?error=oidc")
})
it("checks PKCE, refresh, tenant selection, preconditions and membership revocation through HTTP", async () => {
  const initial = await authenticate()
  const original = access
  const get = async (c: string) => await (await serviceView(request("/api/workspace", c))).json()
  const view = await get(initial)
  expect(access).not.toBe(original)
  expect(view.session).toMatchObject({ actor: { id: person }, orgs: [{ id: org }], tenant: "", demo: false })
  expect(view.data.warehouses).toEqual([])
  expect(JSON.stringify(view)).not.toContain(access)
  const select = await serviceAction(
    request("/api/workspace", initial, {
      origin: base,
      "x-tenant": "",
      "x-csrf-token": view.session.csrf,
      "idempotency-key": randomUUID(),
    }),
    { action: "select", payload: { id: org } },
  )
  expect(select.status).toBe(200)
  expect(await select.json()).toEqual({ result: { id: org } })
  expect(visits.some(({ path }) => path === "GET /api/v1/warehouses")).toBe(false)
  const active = cookieFrom(select)
  expect((await get(initial)).session.actor).toBeNull()
  const start = visits.length
  const selected = await get(active)
  const calls = visits.slice(start)
  expect(calls.length).toBeGreaterThan(1)
  expect(new Set(calls.map((call) => call.requestId)).size).toBe(1)
  expect(new Set(calls.map((call) => call.trace.split("-")[1])).size).toBe(1)
  expect(new Set(calls.map((call) => call.trace.split("-")[2])).size).toBe(calls.length)
  expect(selected.data.warehouses).toEqual([warehouse])
  const key = randomUUID()
  const headers = {
    origin: base,
    "x-tenant": org,
    "x-csrf-token": selected.session.csrf,
    "idempotency-key": key,
    "if-match": "2",
  }
  const edit = { action: "settings.warehouse", payload: { ...warehouse, name: "West" } }
  const patch = (overrides: Record<string, string> = {}, input = edit) =>
    serviceAction(request("/api/workspace", active, { ...headers, ...overrides }), input)
  expect((await patch({ origin: "https://other.invalid" })).status).toBe(403)
  expect((await patch({ "x-csrf-token": "wrong" })).status).toBe(403)
  expect((await patch({ "x-tenant": stranger })).status).toBe(403)
  expect((await patch({}, { ...edit, payload: { ...edit.payload, id: stranger } })).status).toBe(404)
  expect(visits.filter((v) => v.path.startsWith("PATCH"))).toHaveLength(1)
  const updated = await patch()
  expect(updated.status).toBe(200)
  expect((await updated.json()).data.warehouses[0]).toMatchObject({ name: "West", version: 3 })
  expect(visits.find((v) => v.path.startsWith("PATCH"))).toMatchObject({ key, match: '"2"' })
  expect((await patch({ "idempotency-key": randomUUID() })).status).toBe(409)
  throttled = true
  try {
    const limited = await patch()
    expect(limited.status).toBe(429)
    expect(await limited.json()).toMatchObject({
      code: "RATE_LIMIT",
      detail: [expect.stringContaining("Too many requests"), expect.stringContaining("Quá nhiều yêu cầu")],
    })
  } finally {
    throttled = false
  }
  expect((await get(active)).data.warehouses[0].version).toBe(3)
  refused = true
  expect((await patch()).status).toBe(403)
  expect(visits.at(-1)?.path).toBe("PATCH /api/v1/warehouses/" + warehouse.id)
  expect((await get(active)).session.actor).toBeNull()
  refused = false
})
it("clears the server session even when browser keeps a stale cookie", async () => {
  const cookie = await authenticate()
  const { session } = await (await serviceView(request("/api/workspace", cookie))).json()
  const result = await serviceAction(
    request("/api/workspace", cookie, { origin: base, "x-csrf-token": session.csrf, "x-tenant": "" }),
    { action: "logout", payload: {} },
  )
  expect(result.status).toBe(200)
  expect(revoked).toBe(true)
  expect((await (await serviceView(request("/api/workspace", cookie))).json()).session.actor).toBeNull()
})

it("never exposes a synthetic profile or warehouse when signed out", async () => {
  const guest = await serviceView(request("/api/workspace"))
  expect(await guest.json()).toMatchObject({
    session: { actor: null, profiles: [], demo: false },
    data: null,
  })
  const rejected = await serviceAction(request("/api/workspace"), {
    action: "login",
    payload: { id: "linh" },
  })
  expect(rejected.status).toBe(401)
})

if (process.env.PM_IDENTITY_BUILD_TEST === "1") {
  it("signs in through compiled Next routes, edits and blocks the first revoked write in Chrome", async () => {
    const { chromium } = await import("@playwright/test")
    const address = createServer()
    await new Promise<void>((ok) => address.listen(0, "127.0.0.1", ok))
    const endpoint = address.address()
    if (!endpoint || typeof endpoint === "string") throw new Error("missing browser address")
    await new Promise<void>((ok) => address.close(() => ok()))
    const origin = "http://127.0.0.1:" + endpoint.port
    const cli = createRequire(import.meta.url).resolve("next/dist/bin/next")
    const server = spawn(
      process.execPath,
      [cli, "start", "--hostname", "127.0.0.1", "--port", String(endpoint.port)],
      {
        windowsHide: true,
        stdio: "inherit",
        env: {
          ...process.env,
          NODE_ENV: "production",
          PHARMAMATCH_ORIGIN: origin,
          NEXT_TELEMETRY_DISABLED: "1",
        },
      },
    )
    try {
      for (let i = 0; i < 90; i++) {
        if (server.exitCode !== null) throw new Error("production server stopped")
        if (
          await fetch(origin + "/api/workspace").then(
            (r) => r.ok,
            () => false,
          )
        )
          break
        await delay(200)
      }
      const browser = await chromium.launch({ channel: process.env.PM_BROWSER ?? "chrome" })
      try {
        const page = await browser.newPage()
        await page.addInitScript(() => localStorage.setItem("pm-language", "en"))
        page.setDefaultTimeout(12000)
        const button = (name: string) => page.getByRole("button", { name, exact: true })
        await page.goto(origin + "/login")
        await button("Sign in with SSO").click()
        await button("North pharmacy").click()
        await button("Edit").click()
        await page.getByRole("dialog").getByLabel("Name", { exact: true }).fill("West Annex")
        const saved = page.waitForResponse(
          (response) =>
            response.request().method() === "POST" && response.url() === origin + "/api/workspace",
        )
        await button("Save").click()
        expect((await saved).status()).toBe(200)
        expect(warehouse.name).toBe("West Annex")
        await page.getByRole("cell", { name: /West Annex/ }).waitFor()
        await page.reload()
        await page.getByRole("cell", { name: /West Annex/ }).waitFor()
        const before = visits.filter((v) => v.path.startsWith("PATCH")).length
        refused = true
        await button("Edit").click()
        await page.getByRole("dialog").getByLabel("Name", { exact: true }).fill("Never committed")
        await button("Save").click()
        await button("Sign in with SSO").waitFor()
        expect(visits.filter((v) => v.path.startsWith("PATCH"))).toHaveLength(before + 1)
        expect(warehouse.name).toBe("West Annex")
      } finally {
        refused = false
        await browser.close()
      }
    } finally {
      server.kill()
    }
  }, 75000)
}
