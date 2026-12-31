import assert from "node:assert/strict"
import { execFileSync } from "node:child_process"
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs"
import { join } from "node:path"
import AxeBuilder from "@axe-core/playwright"
import { chromium, expect } from "@playwright/test"
import { VisualError, type Step } from "./journey.ts"

const SITE = "http://127.0.0.1:3180"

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

function queryReceivingDbInvariants(): Record<string, unknown> {
  const sql = `
    SELECT json_build_object(
      'checked_at', now(),
      'restricted_tables', (
        SELECT count(*) FROM pg_class
        WHERE relnamespace = 'public'::regnamespace AND relrowsecurity AND relforcerowsecurity
      ),
      'wp08_receiving_rls_tables', (
        SELECT json_agg(json_build_object('table', relname, 'rls', relrowsecurity, 'force', relforcerowsecurity) ORDER BY relname)
        FROM pg_class
        WHERE relnamespace = 'public'::regnamespace
          AND relname IN ('goods_receipts','receipt_lines','inventory_lots','stock_balances','stock_movements','inventory_adjustments','inventory_returns')
      ),
      'bypass_roles', (
        SELECT json_agg(json_build_object('role', rolname, 'bypassrls', rolbypassrls) ORDER BY rolname)
        FROM pg_roles WHERE rolname IN ('pharmamatch_app', 'pharmamatch_login')
      ),
      'stock_movements_triggers', (
        SELECT count(*) FROM pg_trigger t
        JOIN pg_class c ON c.oid = t.tgrelid
        WHERE c.relname = 'stock_movements' AND NOT t.tgisinternal
      ),
      'posted_receipts_count', (SELECT count(*) FROM goods_receipts WHERE status = 'POSTED'),
      'inventory_lots_count', (SELECT count(*) FROM inventory_lots),
      'approved_adjustments_count', (SELECT count(*) FROM inventory_adjustments WHERE status = 'APPROVED'),
      'approved_returns_count', (SELECT count(*) FROM inventory_returns WHERE status = 'APPROVED')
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

export async function receivingJourney(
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
    await step("OIDC sign-in and /receiving queue baseline", async () => {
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

      await page.goto(SITE + "/receiving")
      await expect(page.getByRole("heading", { name: t("Goods receipts", "Phiếu nhập kho"), exact: true })).toBeVisible()
      await expect(page.getByRole("table", { name: t("Goods receipts", "Phiếu nhập kho") })).toBeVisible()
      await snap("before")
      await scan("receiving queue")
    })

    await step("Record a dock rejection and cancel a second draft in the browser", async () => {
      for (const action of ["post", "cancel"] as const) {
        await page.goto(SITE + "/receiving")
        await button("Create receipt", "Tạo phiếu nhập").click()
        const form = page.getByRole("dialog")
        const dispositions = form.locator("select[name^=disp_]")
        await expect(dispositions.first()).toHaveValue("ACCEPTED")
        for (const [index, disposition] of (await dispositions.all()).entries()) {
          await form.getByLabel(t("Lot number", "Số lô"), { exact: true }).nth(index).fill("QA-" + Date.now() + "-" + index)
          await form.getByLabel(t("Expiry date", "Hạn sử dụng"), { exact: true }).nth(index).fill("2029-09-01")
          await disposition.selectOption("REJECTED_AT_DOCK")
        }
        await form.getByRole("button", { name: t("Save draft receipt", "Lưu phiếu nháp") }).click()
        await page.waitForURL(/\/receiving\/[a-f0-9-]{36}$/)
        const receiptId = page.url().split("/").at(-1)
        const label = action === "post" ? t("Post receipt", "Ghi sổ nhập kho") : t("Cancel draft", "Hủy bản nháp")
        await page.getByRole("button", { name: label, exact: true }).click()
        const confirm = page.getByRole("dialog", { name: label })
        await confirm.getByLabel(t("Reason", "Lý do")).fill("Synthetic browser verification")
        const completed = page.waitForResponse((response) =>
          new URL(response.url()).pathname === `/api/master/goods-receipts/${receiptId}/${action}`
          && response.request().method() === "POST"
        )
        await confirm.getByRole("button", { name: label, exact: true }).click()
        const response = await completed
        assert.equal(response.status(), 200)
        const detail = (await response.json()) as {
          data: { receipt: { status: string; acceptedBaseUnits: number }; lines: { lotId: string | null }[] }
        }
        assert.equal(detail.data.receipt.status, action === "post" ? "POSTED" : "CANCELLED")
        assert.equal(detail.data.receipt.acceptedBaseUnits, 0)
        assert(detail.data.lines.every((line) => line.lotId === null))
        await expect(confirm).toBeHidden()
      }
    })

    await step("Inspect /inventory FEFO lots, movements, and mobile layout", async () => {
      await page.goto(SITE + "/inventory")
      await expect(page.getByRole("heading", { name: t("Inventory ledger", "Sổ cái tồn kho"), exact: true })).toBeVisible()
      const invPng = await snap("after")
      mkdirSync("artifacts/wp08", { recursive: true })
      copyFileSync(invPng, "artifacts/wp08/receiving-inventory-ui.png")
      await scan("inventory lots and stock")

      await page.setViewportSize({ width: 390, height: 844 })
      await page.locator("main").waitFor()
      await scan("receiving inventory mobile")
      await snap("mobile")
    })

    await step("Verify PostgreSQL WP08 receiving/inventory >=63 FORCE RLS and stock_movements trigger", async () => {
      const invariants = queryReceivingDbInvariants()
      assert(
        Number(invariants.restricted_tables) >= 63,
        `Expected >=63 RLS tables: ${invariants.restricted_tables}`,
      )
      const tables = invariants.wp08_receiving_rls_tables as {
        table: string
        rls: boolean
        force: boolean
      }[]
      assert.equal(tables.length, 7, `Expected 7 WP08 receiving/inventory RLS tables: ${tables.length}`)
      assert(tables.every((row) => row.rls && row.force))
      const bypass = invariants.bypass_roles as { role: string; bypassrls: boolean }[]
      assert(bypass.every((row) => !row.bypassrls))
      assert(Number(invariants.stock_movements_triggers) >= 1)
      assert(Number(invariants.posted_receipts_count) >= 1)
      assert(Number(invariants.inventory_lots_count) >= 1)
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
