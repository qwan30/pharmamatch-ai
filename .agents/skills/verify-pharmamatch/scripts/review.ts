import assert from "node:assert/strict"
import { execFileSync } from "node:child_process"
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs"
import { join } from "node:path"
import AxeBuilder from "@axe-core/playwright"
import { chromium, expect } from "@playwright/test"
import { VisualError, type Step } from "./journey.ts"

const SITE = "http://127.0.0.1:3180"
const TENANT_A = "11111111-1111-4111-8111-111111111111"

function parseEnv(text: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const line of text.split(/\r?\n/)) {
    const trimmed = line.trim()
    if (!trimmed || trimmed.startsWith("#")) continue
    const idx = trimmed.indexOf("=")
    if (idx > 0) out[trimmed.slice(0, idx)] = trimmed.slice(idx + 1)
  }
  return out
}

function queryReviewDbInvariants(): Record<string, unknown> {
  const sql = `
    SELECT json_build_object(
      'checked_at', now(),
      'restricted_tables', (
        SELECT count(*) FROM pg_class
        WHERE relnamespace = 'public'::regnamespace AND relrowsecurity AND relforcerowsecurity
      ),
      'wp06_rls_tables', (
        SELECT json_agg(json_build_object('table', relname, 'rls', relrowsecurity, 'force', relforcerowsecurity) ORDER BY relname)
        FROM pg_class
        WHERE relnamespace = 'public'::regnamespace AND relname IN ('review_tasks', 'review_actions')
      ),
      'bypass_roles', (
        SELECT json_agg(json_build_object('role', rolname, 'bypassrls', rolbypassrls) ORDER BY rolname)
        FROM pg_roles WHERE rolname IN ('pharmamatch_app', 'pharmamatch_login')
      ),
      'review_actions_immutability_triggers', (
        SELECT count(*) FROM pg_trigger t
        JOIN pg_class c ON c.oid = t.tgrelid
        WHERE c.relname = 'review_actions' AND NOT t.tgisinternal
      ),
      'review_tasks_count', (SELECT count(*) FROM review_tasks),
      'review_actions_count', (SELECT count(*) FROM review_actions),
      'applied_documents_count', (SELECT count(*) FROM documents WHERE status = 'APPLIED')
    );
  `
  const raw = execFileSync(
    "docker",
    [
      "compose",
      "-p",
      process.env.PM_COMPOSE_PROJECT ?? "pmwp01",
      "--env-file",
      ".env.wp01",
      "exec",
      "-T",
      "postgres",
      "psql",
      "-U",
      "postgres",
      "-d",
      "pharmamatch",
      "-v",
      "ON_ERROR_STOP=1",
      "-Atc",
      sql,
    ],
    { encoding: "utf8", windowsHide: true },
  )
  return JSON.parse(raw.trim()) as Record<string, unknown>
}

export async function reviewJourney(
  out: string,
  locale: "vi" | "en",
  headed: boolean,
  steps: Step[],
) {
  const { PM_USER_PASSWORD: password } = parseEnv(readFileSync(".env.wp01", "utf8"))
  assert(password, "Missing PM_USER_PASSWORD in .env.wp01")

  const browser = await chromium.launch({ headless: !headed, slowMo: 120 })
  const context = await browser.newContext({
    viewport: { width: 1440, height: 930 },
    reducedMotion: "reduce",
  })
  const page = await context.newPage()
  page.setDefaultTimeout(20000)

  const t = (en: string, vi: string) => (locale === "vi" ? vi : en)
  const button = (en: string, vi: string) => page.getByRole("button", { name: t(en, vi), exact: true })

  const errors: string[] = []
  const scans: { label: string; violations: string[] }[] = []
  const calls: { path: string; method: string; status: number; requestId?: string; cacheControl?: string }[] = []

  const snap = async (name: string) => {
    await page.evaluate(() => window.scrollTo(0, 0))
    const target = join(out, name + ".png")
    await page.screenshot({ path: target, animations: "disabled", fullPage: true })
    return target
  }

  const scan = async (label: string) => {
    await page.evaluate(() => document.fonts.ready)
    const result = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze()
    const violations = result.violations.map(
      (v) => v.id + " " + v.nodes.map((n) => n.target).join(",") + " " + v.nodes[0].failureSummary,
    )
    if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1)) {
      violations.push("page overflow")
    }
    scans.push({ label, violations })
    if (violations.length) throw new VisualError(violations.join("; "))
  }

  const step = async (name: string, fn: () => Promise<void>) => {
    const start = Date.now()
    let status = "failed"
    try {
      await fn()
      status = "passed"
    } finally {
      steps.push({ name, status, ms: Date.now() - start })
      console.log(name, status)
    }
  }

  page.on("pageerror", (e) => errors.push(e.message))
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text())
  })
  page.on("response", (r) => {
    if (!r.url().startsWith(SITE + "/api/")) return
    const path = new URL(r.url()).pathname
    calls.push({
      path,
      method: r.request().method(),
      status: r.status(),
      requestId: r.headers()["x-request-id"],
      cacheControl: r.headers()["cache-control"],
    })
  })

  try {
    await step("OIDC sign-in and /review queue baseline", async () => {
      await page.addInitScript((lang) => {
        if (location.origin === "http://127.0.0.1:3180") localStorage.setItem("pm-language", lang)
      }, locale)
      await page.goto(SITE + "/login")
      await button("Sign in with SSO", "Đăng nhập SSO").click()
      await page.locator("#username").fill("admin")
      await page.locator("#password").fill(password)
      await page.locator("#kc-login").click()
      await button("Hanoi Pharmacy", "Hanoi Pharmacy").click()
      await page.waitForURL(SITE + "/settings")
      await page.goto(SITE + "/review")
      await page.locator("main").waitFor()
      await expect(page.locator("main")).not.toContainText("404")
      await snap("before")
      await scan("review center queue")
    })

    await step("Resolve an inconsistent price against its source and verify the new revision", async () => {
      const { task, anchor, tag } = JSON.parse(readFileSync(join(out, "review-case.json"), "utf8"))
      assert.match(task, /^[a-f0-9-]{36}$/)
      await page.goto(SITE + "/review/" + task)
      const hold = page.getByTestId("row-hold")
      await expect(hold).toContainText(t("Check the quantity", "Kiểm tra số lượng"))
      await expect(page.locator(".rev-anchor").filter({ hasText: tag }).first()).toContainText("25000")
      await button("Claim task (15m)", "Nhận duyệt (15 phút)").click()
      const price = page.locator('input[name="unitPriceVnd"]')
      await expect(price).toBeEnabled()
      await expect(price).toHaveValue("12300")
      await expect(button("Confirm match", "Xác nhận khớp")).toHaveCount(0)
      await hold.scrollIntoViewIfNeeded()
      await page.screenshot({ path: join(out, "price-hold.png") })
      await price.fill("12500")
      await page.locator('input[name="reason"]').fill("Verify synthetic line price against source total")
      const [reply] = await Promise.all([
        page.waitForResponse(SITE + "/api/master/review/tasks/" + task + "/correct"),
        button("Save correction", "Lưu chỉnh sửa").click(),
      ])
      const result = (await reply.json()).data
      assert(reply.ok(), "Correction failed " + reply.status())
      assert.deepEqual(result.row.evidenceIds, [anchor])
      assert.equal(result.row.unitPriceVnd, "12500")
      assert.equal(result.row.revisionNo, 2)
      assert.deepEqual(result.row.issues, [])
      assert(result.rematchJobId)
      await page.reload()
      await expect(price).toHaveValue("12500")
      await expect(hold).toHaveCount(0)
      await snap("corrected-price")
    })

    await step("Inspect connected /review/:taskId 3-pane detail and mobile layout", async () => {
      const listRes = await page.request.get(`${SITE}/api/master/review/tasks?limit=20`, {
        headers: { "X-Tenant": TENANT_A },
      })
      assert(listRes.ok(), `Expected 200 on /api/master/review/tasks, got ${listRes.status()}`)
      const listBody = (await listRes.json()) as { data?: { id: string }[] }
      const tasks = listBody.data ?? []
      assert(tasks.length >= 1, "Expected at least 1 review task in Tenant A")
      const taskId = tasks[0].id

      await page.goto(`${SITE}/review/${taskId}`)
      await page.locator("main").waitFor()
      await expect(page.locator("main")).not.toContainText("404")
      const detailPng = await snap("after")
      mkdirSync("artifacts/wp06", { recursive: true })
      copyFileSync(detailPng, "artifacts/wp06/review-center-ui.png")
      await scan("review center task detail")

      await page.setViewportSize({ width: 390, height: 844 })
      await page.locator("main").waitFor()
      await scan("review center mobile")
      await snap("mobile")
    })

    await step("Verify PostgreSQL WP06 43 FORCE RLS tables and append-only review_actions", async () => {
      const invariants = queryReviewDbInvariants()
      assert(Number(invariants.restricted_tables) >= 43, `Expected >=43 RLS tables: ${invariants.restricted_tables}`)
      const wp06Tables = invariants.wp06_rls_tables as { table: string; rls: boolean; force: boolean }[]
      assert.equal(wp06Tables.length, 2)
      assert(wp06Tables.every((row) => row.rls && row.force))
      const bypass = invariants.bypass_roles as { role: string; bypassrls: boolean }[]
      assert(bypass.every((row) => !row.bypassrls))
      assert(Number(invariants.review_actions_immutability_triggers) >= 1)
      assert(Number(invariants.review_tasks_count) >= 1)
      assert(Number(invariants.review_actions_count) >= 1)
      assert(Number(invariants.applied_documents_count) >= 1)
      writeFileSync(join(out, "db-invariants.json"), JSON.stringify(invariants, null, 2) + "\n")
    })

    assert.deepEqual(errors, [])
  } catch (err) {
    if (page.url().startsWith(SITE)) await snap("failure")
    throw err
  } finally {
    writeFileSync(join(out, "api-response.json"), JSON.stringify(calls, null, 2) + "\n")
    writeFileSync(join(out, "browser.json"), JSON.stringify({ calls, errors, scans }, null, 2) + "\n")
    await browser.close()
  }
  return { scans, errors }
}
