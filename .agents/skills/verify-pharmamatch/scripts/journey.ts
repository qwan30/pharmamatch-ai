import { chromium, type Page, expect } from "@playwright/test"
import { AxeBuilder } from "@axe-core/playwright"
import { execFileSync } from "node:child_process"
import { readFileSync, writeFileSync } from "node:fs"
import { join } from "node:path"
import assert from "node:assert/strict"
import { parseEnv } from "node:util"

const site = "http://127.0.0.1:3180"
const tenantA = "11111111-1111-4111-8111-111111111111"
const tenantB = "22222222-2222-4222-8222-222222222222"
const python = process.platform === "win32" ? "py" : "python3"
const args = process.platform === "win32" ? ["-3.12"] : []
const db = (restore = false) =>
  JSON.parse(
    execFileSync(python, [...args, "scripts/wp01/evidence.py", ...(restore ? ["restore"] : [])], {
      encoding: "utf8",
      windowsHide: true,
    }),
  )

export class VisualError extends Error {}
export type Step = { name: string; status: string; ms: number }
export const BROWSER_RECORD_FIELDS = [
  "viewport",
  "test_identity",
  "input_id",
  "expected_result",
  "observed_result",
  "trace_id",
  "failed_requests",
  "latency_ms",
  "screenshot",
  "severity",
  "reproduction_steps",
] as const
export type BrowserRecording = {
  viewport: { width: number; height: number }
  test_identity: string
  input_id: string
  expected_result: string
  observed_result: {
    status: string
    passed_steps: number
    failed_steps: string[]
    console_errors: string[]
    failed_requests: string[]
  }
  trace_id: string | null
  failed_requests: string[]
  latency_ms: number
  screenshot: string | null
  severity: "none" | "warning" | "error"
  reproduction_steps: string[]
}
export function buildBrowserRecording(input: {
  name: string
  scope: string
  locale: string
  viewport: { width: number; height: number }
  status: string
  steps: Step[]
  consoleErrors: string[]
  failedRequests: string[]
  latencyMs: number
  traceId: string | null
  screenshot: string | null
}): BrowserRecording {
  const failedSteps = input.steps.filter((step) => step.status !== "passed").map((step) => step.name)
  const severity = input.status !== "passed" ? "error" : input.failedRequests.length || input.consoleErrors.length ? "warning" : "none"
  return {
    viewport: input.viewport,
    test_identity: `synthetic verifier identity (${input.locale})`,
    input_id: `${input.name}:${input.scope}`,
    expected_result: `Configured ${input.scope} completes all API, browser, accessibility, and safety assertions`,
    observed_result: {
      status: input.status,
      passed_steps: input.steps.filter((step) => step.status === "passed").length,
      failed_steps: failedSteps,
      console_errors: input.consoleErrors,
      failed_requests: input.failedRequests,
    },
    trace_id: input.traceId,
    failed_requests: input.failedRequests,
    latency_ms: input.latencyMs,
    screenshot: input.screenshot,
    severity,
    reproduction_steps: input.steps.map((step) => step.name),
  }
}
export async function journey(out: string, locale: string, headed: boolean, steps: Step[]) {
  const { PM_USER_PASSWORD: password } = parseEnv(readFileSync(".env.wp01", "utf8"))
  assert(password)
  const browser = await chromium.launch({ headless: !headed })
  const vi = locale === "vi"
  const t = (en: string, local: string) => (vi ? local : en)
  const errors: string[] = []
  const http: { method: string; status: number; tenant?: string; warehouses?: string[] }[] = []
  const scans: { label: string; violations: string[] }[] = []
  const save = (name: string, value: unknown) =>
    writeFileSync(join(out, name), JSON.stringify(value, null, 2) + "\n")
  const before = db()
  const audit: Record<string, unknown> = { before }
  let current: Page | undefined
  const step = async (name: string, action: () => Promise<void>) => {
    const start = Date.now()
    let status = "failed"
    try {
      await action()
      status = "passed"
    } finally {
      steps.push({ name, status, ms: Date.now() - start })
      console.log(name, status)
    }
  }
  const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true })
  const login = async (user: string) => {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      reducedMotion: "reduce",
    })
    const p = await context.newPage()
    current = p
    p.setDefaultTimeout(16000)
    p.on("pageerror", (e) => errors.push(e.name + " " + e.message.split("\n")[0].slice(0, 100)))
    p.on("console", (m) => {
      if (
        m.type() === "error" &&
        !(
          m.text().startsWith("Failed to load resource") &&
          m.text().includes("403") &&
          m.location().url === site + "/api/workspace"
        )
      )
        errors.push(m.text().split("?")[0].slice(0, 120))
    })
    p.on("response", (res) => {
      if (!res.url().startsWith(site + "/api/workspace")) return
      http.push({ method: res.request().method(), status: res.status() })
      if (!res.headers()["cache-control"]?.includes("no-store")) errors.push("Cacheable workspace response")
    })
    await p.addInitScript({
      content: `if(location.origin==="http://127.0.0.1:3180"){
     localStorage.setItem("pm-language",${JSON.stringify(locale)})
     const monitor=()=>{
       if (document.body?.innerText.includes("Saigon Central")) sessionStorage.setItem("expect-south","1")
       if(sessionStorage.getItem("expect-south")==="1"&&document.body?.innerText.includes("Hanoi Central"))sessionStorage.setItem("stale","true")
       requestAnimationFrame(monitor)
     }
     requestAnimationFrame(monitor)
   }`,
    })
    await p.goto(site + "/login")
    await button(p, t("Sign in with SSO", "Đăng nhập SSO")).click()
    await p.waitForURL("http://127.0.0.1:8180/realms/pharmamatch/protocol/openid-connect/auth**")
    const authorize = new URL(p.url())
    assert.equal(authorize.searchParams.get("code_challenge_method"), "S256")
    assert(authorize.searchParams.get("code_challenge"))
    await p.locator("#username").fill(user)
    await p.locator("#password").fill(password)
    await p.locator("#kc-login").click()
    await p.waitForURL(site + "/select-organization")
    await button(p, user === "south" ? "Saigon Pharmacy" : "Hanoi Pharmacy").click()
    await p.waitForURL(site + "/settings")
    await expect(p.getByRole("cell", { name: user === "south" ? /SAIGON/ : /HANOI/ })).toBeVisible()
    const cookie = (await context.cookies(site)).find((c) => c.name === "pm-service")
    assert(cookie?.httpOnly && cookie.sameSite === "Lax")
    return p
  }
  const scan = async (p: Page, label: string) => {
    const state = await p.request.get(site + "/api/workspace")
    assert.equal(state.status(), 200)
    const wire = await state.json()
    assert(!JSON.stringify(wire).includes("access_token"))
    http.push({
      method: "GET",
      status: state.status(),
      tenant: wire.session.tenant,
      warehouses: wire.data?.warehouses?.map((w: { id: string }) => w.id),
    })
    if (wire.session.tenant)
      await expect(p.locator("main")).toHaveAttribute("data-query-scope", wire.session.tenant)
    await p.evaluate(() => document.fonts.ready)
    const report = await new AxeBuilder({ page: p })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze()
    const violations = report.violations.map(
      (v) => v.id + " " + v.nodes.map((n) => n.target).join(",") + " " + v.nodes[0].failureSummary,
    )
    if (await p.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1))
      violations.push("page overflow")
    scans.push({ label, violations })
    if (violations.length) throw new VisualError(violations.join("; "))
  }
  const saveButton = t("Save", "Lưu")
  const editButton = t("Edit", "Sửa")
  const snap = async (page: Page, name: string) =>
    page.screenshot({ path: join(out, name + ".png"), animations: "disabled" })
  let revoked = false
  let manager: Page, admin: Page
  try {
    assert(before.restricted_tables >= 24)
    assert.equal(before.manager, "ACTIVE")
    assert.equal(before.warehouses.length, 2)
    await step("AT-40 Buyer switches organization and uses Back", async () => {
      const p = await login("buyer")
      await expect(button(p, editButton)).toHaveCount(0)
      await scan(p, "buyer")
      await button(p, t("Switch organization", "Chuyển tổ chức")).click()
      await button(p, "Saigon Pharmacy").click()
      await expect(p.getByRole("cell", { name: /SAIGON/ })).toBeVisible()
      await p.waitForFunction(() => sessionStorage.getItem("expect-south") === "1")
      await p.goBack()
      await expect(p.getByRole("cell", { name: /SAIGON/ })).toBeVisible()
      await expect(p.locator("main")).not.toContainText("Hanoi Central")
      const response = await p.request.get(site + "/api/workspace")
      const state = await response.json()
      assert.equal(state.session.tenant, tenantB)
      assert.deepEqual(
        state.data.warehouses.map((w: { id: string }) => w.id),
        [before.warehouses[1].id],
      )
      assert.equal(await p.evaluate(() => sessionStorage.getItem("stale")), null)
      await scan(p, "switched")
      await snap(p, "switched")
    })
    await step("AT-01 A manager edits a warehouse through the BFF", async () => {
      manager = await login("manager")
      await scan(manager, "manager")
      await snap(manager, "before")
      await button(manager, editButton).click()
      const dialog = manager.getByRole("dialog")
      const newName = "Hanoi Central " + (before.warehouses[0].version + 1)
      await dialog.locator('[name="name"]').fill(newName)
      const saved = manager.waitForResponse(
        (r) => r.url() === site + "/api/workspace" && r.request().method() === "POST",
      )
      await button(manager, saveButton).click()
      assert.equal((await saved).status(), 200)
      await expect(manager.getByRole("cell", { name: new RegExp(newName) })).toBeVisible()
      await manager.reload()
      await expect(manager.getByRole("cell", { name: new RegExp(newName) })).toBeVisible()
      const after = db()
      assert.equal(after.warehouses[0].version, before.warehouses[0].version + 1)
      assert.equal(after.warehouses[0].name, newName)
      assert.deepEqual(after.warehouses[1], before.warehouses[1])
      audit.allowed = after
      await snap(manager, "after")
    })
    await step("AT-36 separate administrator revokes manager", async () => {
      admin = await login("admin")
      await button(admin, t("Members", "Thành viên")).click()
      const row = admin.getByRole("row").filter({ hasText: "Manager Synthetic" })
      await row.getByRole("button", { name: editButton }).click()
      await admin.locator('[name="active"]').uncheck()
      const saved = admin.waitForResponse(
        (r) => r.url() === site + "/api/workspace" && r.request().method() === "POST",
      )
      await button(admin, saveButton).click()
      assert.equal((await saved).status(), 200)
      revoked = true
      await expect(admin.getByRole("dialog")).toHaveCount(0)
      const revokedState = db()
      audit.revoked = revokedState
      assert.equal(revokedState.manager, "REVOKED")
      await scan(admin, "membership")
    })
    await step("AT-36 next valid mutation denied and INV-10 audit persists", async () => {
      current = manager
      await button(manager, editButton).click()
      await manager.getByRole("dialog").locator('[name="name"]').fill("Should never persist")
      const saved = manager.waitForResponse(
        (r) => r.url() === site + "/api/workspace" && r.request().method() === "POST",
      )
      await button(manager, saveButton).click()
      const denied = await saved
      assert.equal(denied.status(), 403)
      const attempted = denied.request().postDataJSON()
      assert.equal(attempted.payload.version, before.warehouses[0].version + 1)
      assert.equal(denied.request().headers()["x-tenant"], tenantA)
      await button(manager, t("Sign in with SSO", "Đăng nhập SSO")).waitFor()
      await expect(manager.locator("main")).not.toContainText("Hanoi Central")
      assert(!(await manager.context().cookies(site)).some((c) => c.name === "pm-service"))
      const cleared = await (await manager.request.get(site + "/api/workspace")).json()
      assert.equal(cleared.data, null)
      const after = db()
      assert.deepEqual(after.warehouses, (audit.allowed as typeof after).warehouses)
      assert.deepEqual(
        after.events.slice(-2).map((r: { action: string }) => r.action),
        ["revokeMember", "denied"],
      )
      assert.equal(after.events.at(-1).actor_id, "10000000-0000-4000-8000-000000000002")
      assert.equal(after.events.at(-1).entity_id, after.warehouses[0].id)
      assert.equal(after.events.at(-1).version, after.warehouses[0].version)
      audit.denied = after
      await snap(manager, "denied")
      await scan(manager, "signed out")
    })
    await step("Restore membership and inspect audit", async () => {
      current = admin
      const row = admin.getByRole("row").filter({ hasText: "Manager Synthetic" })
      await row.getByRole("button", { name: editButton }).click()
      await admin.locator('[name="active"]').check()
      await button(admin, saveButton).click()
      await expect(admin.getByRole("dialog")).toHaveCount(0)
      assert.equal(db().manager, "ACTIVE")
      revoked = false
      await button(admin, t("Audit", "Nhật ký")).click()
      const events = admin.getByRole("table", { name: t("Audit events", "Sự kiện kiểm toán") })
      const revocation = (audit.revoked as typeof before).events.at(-1)
      assert.equal(revocation.action, "revokeMember")
      const revokedRow = events.getByRole("row").filter({ hasText: revocation.request_id })
      await expect(revokedRow).toContainText("revokeMember")
      await expect(revokedRow).toContainText("10000000-0000-4000-8000-000000000003")
      const next = button(admin, t("Next", "Tiếp"))
      if (await next.isVisible()) {
        await next.click()
        await expect(admin.getByText(t("Page 2", "Trang 2"), { exact: true })).toBeVisible()
      }
      await admin.locator("input[name=q]").fill(revocation.request_id)
      await admin.locator("input[name=action]").fill("revokeMember")
      await button(admin, t("Apply filters", "Áp dụng bộ lọc")).click()
      await expect(events.locator("tbody tr")).toHaveCount(1)
      await revokedRow.locator("summary").click()
      await expect(revokedRow.getByText("Trace " + revocation.trace_id)).toBeVisible()
      const refreshed = admin.waitForResponse(res => new URL(res.url()).pathname === "/api/master/audit-events")
      await button(admin, t("Refresh", "Làm mới")).click()
      assert.equal((await refreshed).status(), 200)
      await snap(admin, "audit")
      await scan(admin, "audit")
    })
    await step("Configure an independent pharmacy, warehouse, member and policy", async () => {
      const admin = await login("south")
      const slug = "verify-" + Date.now()
      const dialog = admin.getByRole("dialog")
      const field = (name: string) => dialog.locator('[name="' + name + '"]')
      const submit = async () => {
        const response = admin.waitForResponse(
          (r) => r.url() === site + "/api/workspace" && r.request().method() === "POST",
        )
        await dialog.getByRole("button", { name: saveButton, exact: true }).click()
        assert.equal((await response).status(), 200)
        await expect(dialog).toHaveCount(0)
      }
      await button(admin, t("Create organization", "Tạo tổ chức")).click()
      await field("name").fill(slug)
      await field("slug").fill(slug)
      await submit()
      await expect(admin.locator("strong").filter({ hasText: slug }).first()).toBeVisible()
      await button(admin, t("Add warehouse", "Thêm kho")).click()
      await field("name").fill("West Annex")
      await field("code").fill("WEST")
      await field("location").fill("Test district")
      await submit()
      await expect(admin.getByRole("cell", { name: /WEST/ })).toBeVisible()
      await button(admin, t("General", "Chung")).click()
      await admin.locator('input[name="name"]').fill("Branch " + slug)
      await admin.locator('input[name="tokenLimit"]').fill("4321")
      await button(admin, t("Save changes", "Lưu thay đổi")).click()
      await expect(
        admin
          .locator("strong")
          .filter({ hasText: "Branch " + slug })
          .first(),
      ).toBeVisible()
      await button(admin, t("Members", "Thành viên")).click()
      await button(admin, t("Add member", "Thêm thành viên")).click()
      await field("email").fill("invite@example.invalid")
      await dialog.locator('input[value="Buyer"]').check()
      await submit()
      await expect(admin.getByRole("row").filter({ hasText: "Invite Synthetic" })).toBeVisible()
      await button(admin, t("Approval policies", "Chính sách duyệt")).click()
      await button(admin, t("New policy", "Chính sách mới")).click()
      await field("name").fill("Branch review")
      await field("threshold").fill("3200000")
      await field("approvers").fill("2")
      await submit()
      const activate = button(admin, t("Activate", "Kích hoạt"))
      await activate.click()
      await expect(activate).toHaveCount(0)
      await admin.reload()
      await expect(admin.getByRole("cell", { name: /WEST/ })).toBeVisible()
      await button(admin, t("General", "Chung")).click()
      await expect(admin.locator('input[name="tokenLimit"]')).toHaveValue("4321")
      await button(admin, t("Approval policies", "Chính sách duyệt")).click()
      await expect(admin.getByRole("heading", { name: "Branch review" })).toBeVisible()
      await expect(activate).toHaveCount(0)
      await snap(admin, "policy")
    })
    assert.deepEqual(errors, [])
    assert(http.some((x) => x.tenant === tenantA) && http.some((x) => x.tenant === tenantB))
    for (const req of http.filter((r) => r.warehouses?.length)) {
      const warehouse = before.warehouses.find((w: { tenant: string }) => w.tenant === req.tenant)
      assert.deepEqual(req.warehouses, [warehouse.id])
    }
  } catch (err) {
    if (current?.url().startsWith(site)) await snap(current, "failure")
    throw err
  } finally {
    save("db-invariants.json", audit)
    save("browser.json", { responses: http, scans, errors })
    await browser.close()
    if (revoked) db(true)
  }
  return { scans, errors }
}
