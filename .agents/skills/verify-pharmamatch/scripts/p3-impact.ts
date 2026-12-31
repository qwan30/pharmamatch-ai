import assert from "node:assert/strict"
import { randomInt } from "node:crypto"
import { mkdirSync, readFileSync, writeFileSync } from "node:fs"
import { parseEnv } from "node:util"
import { chromium, expect } from "@playwright/test"
import AxeBuilder from "@axe-core/playwright"
import type { ImpactReport } from "../../../../contracts/generated/typescript/core.ts"

const site = "http://127.0.0.1:3180"
const endpoint = site + "/api/master/reports/impact"
const out = "artifacts/verify/p2-p5"
mkdirSync(out, { recursive: true })
const { PM_USER_PASSWORD: password } = parseEnv(readFileSync(".env.wp01", "utf8"))
assert(password)
const browser = await chromium.launch()
try {
  for (const locale of ["en", "vi"]) {
    const vi = locale === "vi"
    const context = await browser.newContext({ reducedMotion: "reduce" })
    const page = await context.newPage()
    const errors: string[] = []
    page.on("pageerror", (e) => errors.push(e.message))
    page.setDefaultTimeout(30000)
    await page.addInitScript((lang) => {
      if (location.origin === "http://127.0.0.1:3180") localStorage.setItem("pm-language", lang)
    }, locale)
    await page.goto(site + "/login")
    await page.getByRole("button", { name: vi ? "Đăng nhập SSO" : "Sign in with SSO" }).click()
    await page.waitForURL("http://127.0.0.1:8180/realms/pharmamatch/protocol/openid-connect/auth**")
    await page.locator("#username").fill("admin")
    await page.locator("#password").fill(password)
    await page.locator("#kc-login").click()
    await page.getByRole("button", { name: "Hanoi Pharmacy" }).click()
    await page.waitForURL(site + "/settings")

    async function load(reload: boolean): Promise<ImpactReport> {
      const read = page.waitForResponse(endpoint)
      if (reload) await page.reload()
      else await page.goto(site + "/reports/ai-quality")
      const response = await read
      assert.equal(response.status(), 200)
      assert.match(response.headers()["cache-control"], /no-store/)
      return (await response.json()).data
    }

    const before = await load(false)
    const panel = page.getByTestId("impact")
    const caseId = "SYN-" + randomInt(100000, 1000000)
    const form = panel.locator("form")
    await panel.locator("summary").click()
    for (const [index, arm] of ["MANUAL", "TRADITIONAL", "AI_ASSISTED", "AI_ASSISTED"].entries()) {
      await form.locator('[name="caseId"]').fill(caseId)
      await form.locator('[name="arm"]').selectOption(arm)
      await form.locator('[name="valid"]').selectOption("true")
      const ai = arm === "AI_ASSISTED"
      const metrics = {
        reviewSeconds: 10,
        procurementSeconds: 10,
        checkingSeconds: 4,
        correctionSeconds: 2,
        elapsedSeconds: 32,
        aiWaitSeconds: ai ? 10 : 0,
        rows: 5,
        autoMatched: ai ? 3 : 0,
        reviewed: ai ? 2 : 5,
        knownDiscrepancies: 2,
        detected: 1,
        falsePositives: 0,
        rework: 1,
        hourlyVnd: 3600,
        aiVnd: ai ? 7 : 0,
        readySeconds: 12,
        leadSeconds: 20,
      }
      for (const [name, value] of Object.entries(metrics))
        await form.locator('[name="' + name + '"]').fill(String(value))
      await form.getByRole("checkbox").check()
      const posted = page.waitForResponse((r) => r.url() === endpoint && r.request().method() === "POST")
      await form.getByRole("button").click()
      if (index === 3) {
        assert.equal((await posted).status(), 409)
        await expect(form.getByRole("alert")).toBeVisible()
        break
      }
      assert.equal((await posted).status(), 201)
      await expect(form.getByRole("status")).toContainText(caseId, { timeout: 20000 })
    }
    const after = await load(true)
    assert.equal(after.triplets, before.triplets + 1)
    assert.equal(after.matchedArms[2].aiVnd, before.matchedArms[2].aiVnd + 7)
    await expect(panel).toContainText(vi ? "Hồ sơ đủ ba phương pháp" : "Complete cases")
    await panel.locator("summary").click()
    for (const width of [1440, 375]) {
      await page.setViewportSize({ width, height: 900 })
      await page.evaluate(() => document.fonts.ready)
      await expect
        .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
        .toBeLessThanOrEqual(width + 1)
      const prefix = out + "/p3-" + locale + "-" + width
      await panel.screenshot({ path: prefix + ".png" })
      const scan = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
        .analyze()
      const violations = scan.violations.map((v) => ({ id: v.id, targets: v.nodes.map((n) => n.target) }))
      writeFileSync(prefix + ".json", JSON.stringify({ caseId, after, errors, violations }, null, 2))
      assert.deepEqual(violations, [])
      assert.deepEqual(errors, [])
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1))
    }
    console.log(locale, caseId, after.triplets)
    await context.close()
  }
} finally {
  await browser.close()
}
