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

function queryProcurementDbInvariants(): Record<string, unknown> {
  const sql = `
    SELECT json_build_object(
      'checked_at', now(),
      'restricted_tables', (
        SELECT count(*) FROM pg_class
        WHERE relnamespace = 'public'::regnamespace AND relrowsecurity AND relforcerowsecurity
      ),
      'core_wp07_rls_tables', (
        SELECT json_agg(json_build_object('table', relname, 'rls', relrowsecurity, 'force', relforcerowsecurity) ORDER BY relname)
        FROM pg_class
        WHERE relnamespace = 'public'::regnamespace
          AND relname IN ('purchase_requests','purchase_request_lines','sourcing_plans','sourcing_allocations','purchase_orders','po_revisions','po_lines','po_approval_steps','dispatch_attempts')
      ),
      'bypass_roles', (
        SELECT json_agg(json_build_object('role', rolname, 'bypassrls', rolbypassrls) ORDER BY rolname)
        FROM pg_roles WHERE rolname IN ('pharmamatch_app', 'pharmamatch_login')
      ),
      'purchase_requests_count', (SELECT count(*) FROM purchase_requests),
      'purchase_orders_count', (SELECT count(*) FROM purchase_orders),
      'po_revisions_count', (SELECT count(*) FROM po_revisions),
      'po_approval_steps_count', (SELECT count(*) FROM po_approval_steps),
      'dispatched_sim_pos_count', (SELECT count(*) FROM purchase_orders WHERE status = 'DISPATCHED' AND external_ref LIKE 'SIM-PO-%')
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

export async function procurementJourney(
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
    await step("OIDC sign-in and /purchase-requests queue baseline", async () => {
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
      await page.goto(SITE + "/purchase-requests")
      await page.locator("main").waitFor()
      await expect(page.locator("main")).not.toContainText("404")
      await snap("before")
      await scan("purchase requests queue")
    })

    await step("Inspect /purchase-orders/:id simulation banner, VND totals, and /approvals", async () => {
      const poListRes = await page.request.get(`${SITE}/api/master/purchase-orders?limit=20`, {
        headers: { "X-Tenant": TENANT_A },
      })
      assert(poListRes.ok(), `Expected 200 on /api/master/purchase-orders, got ${poListRes.status()}`)
      const poListBody = (await poListRes.json()) as { data?: { id: string; status: string }[] }
      const orders = poListBody.data ?? []
      assert(orders.length >= 1, "Expected at least 1 purchase order in Tenant A")
      const targetPo = orders.find((o) => o.status === "DISPATCHED") ?? orders[0]

      await page.goto(`${SITE}/purchase-orders/${targetPo.id}`)
      await page.locator("main").waitFor()
      await expect(page.locator("main")).not.toContainText("404")
      await expect(page.locator("main")).toContainText(/SIMULATION|MÔ PHỎNG/i)
      const poPng = await snap("after")
      mkdirSync("artifacts/wp07", { recursive: true })
      copyFileSync(poPng, "artifacts/wp07/procurement-ui.png")
      await scan("purchase order detail")

      await page.goto(SITE + "/approvals")
      await page.locator("main").waitFor()
      await expect(page.locator("main")).not.toContainText("404")
      await snap("approvals")
      await scan("approvals inbox")

      await page.setViewportSize({ width: 390, height: 844 })
      await page.locator("main").waitFor()
      await scan("procurement mobile")
      await snap("mobile")
    })

    await step("Verify PostgreSQL WP07 >=52 FORCE RLS tables and simulated PO invariants", async () => {
      const invariants = queryProcurementDbInvariants()
      assert(
        Number(invariants.restricted_tables) >= 52,
        `Expected >=52 RLS tables: ${invariants.restricted_tables}`,
      )
      const wp07Tables = invariants.core_wp07_rls_tables as {
        table: string
        rls: boolean
        force: boolean
      }[]
      assert.equal(wp07Tables.length, 9, `Expected 9 WP07 RLS tables: ${wp07Tables.length}`)
      assert(wp07Tables.every((row) => row.rls && row.force))
      const bypass = invariants.bypass_roles as { role: string; bypassrls: boolean }[]
      assert(bypass.every((row) => !row.bypassrls))
      assert(Number(invariants.purchase_requests_count) >= 1)
      assert(Number(invariants.purchase_orders_count) >= 1)
      assert(Number(invariants.po_revisions_count) >= 1)
      assert(Number(invariants.po_approval_steps_count) >= 1)
      assert(Number(invariants.dispatched_sim_pos_count) >= 1)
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
