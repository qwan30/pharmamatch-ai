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

function queryInvoicingDbInvariants(): Record<string, unknown> {
  const sql = `
    SELECT json_build_object(
      'checked_at', now(),
      'restricted_tables', (
        SELECT count(*) FROM pg_class
        WHERE relnamespace = 'public'::regnamespace AND relrowsecurity AND relforcerowsecurity
      ),
      'wp08_invoicing_rls_tables', (
        SELECT json_agg(json_build_object('table', relname, 'rls', relrowsecurity, 'force', relforcerowsecurity) ORDER BY relname)
        FROM pg_class
        WHERE relnamespace = 'public'::regnamespace
          AND relname IN ('supplier_invoices','invoice_lines','invoice_allocations','reconciliation_issues')
      ),
      'bypass_roles', (
        SELECT json_agg(json_build_object('role', rolname, 'bypassrls', rolbypassrls) ORDER BY rolname)
        FROM pg_roles WHERE rolname IN ('pharmamatch_app', 'pharmamatch_login')
      ),
      'accepted_invoices_count', (SELECT count(*) FROM supplier_invoices WHERE status = 'ACCEPTED'),
      'payment_initiated_true_count', (SELECT count(*) FROM supplier_invoices WHERE payment_initiated = true),
      'closed_pos_count', (SELECT count(*) FROM purchase_orders WHERE status = 'CLOSED')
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

export async function invoicingJourney(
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
    await step("OIDC sign-in and /invoices queue baseline", async () => {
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

      await page.goto(SITE + "/invoices")
      await expect(page.getByRole("heading", { name: t("Supplier invoices", "Hóa đơn nhà cung cấp"), exact: true })).toBeVisible()
      await expect(page.getByRole("table", { name: t("Supplier invoices", "Hóa đơn nhà cung cấp") })).toBeVisible()
      await snap("before")
      await scan("invoices queue")
    })

    await step("Invoice filters use the Core exception and missing-link states", async () => {
      for (const { status, label } of [
        { status: "EXCEPTION", label: t("Has exceptions", "Có chênh lệch") },
        { status: "NEEDS_LINK", label: t("Needs PO link", "Cần liên kết đơn mua") },
      ]) {
        const filtered = page.waitForResponse((response) => {
          const url = new URL(response.url())
          return url.pathname === "/api/master/invoices" && url.searchParams.get("status") === status
        })
        await button(label, label).click()
        assert.equal((await filtered).status(), 200)
      }
    })

    await step("Inspect /invoices/:id 3-way reconciliation and mobile layout", async () => {
      const invRes = await page.request.get(`${SITE}/api/master/invoices?limit=20`, {
        headers: { "X-Tenant": TENANT_A },
      })
      assert(invRes.ok(), `Expected 200 on /api/master/invoices, got ${invRes.status()}`)
      const invBody = (await invRes.json()) as { data?: { id: string; status: string; invoiceNo: string }[] }
      const invoices = invBody.data ?? []
      assert(invoices.length >= 1, "Expected at least 1 supplier invoice in Tenant A")
      const target = invoices.find((i) => i.status === "ACCEPTED") ?? invoices[0]

      await page.goto(`${SITE}/invoices/${target.id}`)
      await expect(page.getByRole("heading", { name: target.invoiceNo })).toBeVisible()
      const invPng = await snap("after")
      mkdirSync("artifacts/wp08", { recursive: true })
      copyFileSync(invPng, "artifacts/wp08/invoicing-ui.png")
      await scan("invoice 3-way reconciliation detail")

      await page.setViewportSize({ width: 390, height: 844 })
      await page.locator("main").waitFor()
      await scan("invoicing mobile")
      await snap("mobile")
    })

    await step("Verify PostgreSQL WP08 invoicing >=63 FORCE RLS and zero-payment invariants", async () => {
      const invariants = queryInvoicingDbInvariants()
      assert(
        Number(invariants.restricted_tables) >= 63,
        `Expected >=63 RLS tables: ${invariants.restricted_tables}`,
      )
      const tables = invariants.wp08_invoicing_rls_tables as {
        table: string
        rls: boolean
        force: boolean
      }[]
      assert.equal(tables.length, 4, `Expected 4 WP08 invoicing RLS tables: ${tables.length}`)
      assert(tables.every((row) => row.rls && row.force))
      const bypass = invariants.bypass_roles as { role: string; bypassrls: boolean }[]
      assert(bypass.every((row) => !row.bypassrls))
      assert(Number(invariants.accepted_invoices_count) >= 1)
      assert.equal(Number(invariants.payment_initiated_true_count), 0)
      assert(Number(invariants.closed_pos_count) >= 1)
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
