import assert from "node:assert/strict"
import AxeBuilder from "@axe-core/playwright"
import { readFileSync, writeFileSync } from "node:fs"
import { join } from "node:path"
import { parseEnv } from "node:util"
import { chromium, expect, type Locator } from "@playwright/test"
import type { SourcingPlanPreview, SourcingCommitResult } from "../../../../contracts/generated/typescript/core.ts"

const [requestId, documentId, offerId, output] = process.argv.slice(2)
const { PM_USER_PASSWORD: password } = parseEnv(readFileSync(".env.wp01", "utf8"))
assert(password && requestId && documentId && offerId && output)
const site = "http://127.0.0.1:3180"
const vi = process.env.PM_BUYER_LOCALE === "vi"
const browser = await chromium.launch({ headless: process.env.PM_BUYER_HEADED !== "1" })
const context = await browser.newContext({ viewport: { width: 1440, height: 930 }, reducedMotion: "reduce" })
const page = await context.newPage()
page.setDefaultTimeout(20000)
const errors: string[] = []
page.on("pageerror", (error) => errors.push(error.message))
const scope = "/purchase-requests/" + requestId
const preview = page.getByTestId("sourcing-preview")
const confirm = page.getByTestId("confirm-sourcing")
const budget = page.locator('input[name="budgetVnd"]')

async function action<T>(button: Locator, name: "preview" | "commit"): Promise<T> {
  const [response] = await Promise.all([
    page.waitForResponse(site + "/api/master" + scope + "/sourcing/" + name),
    button.click(),
  ])
  const body = await response.json()
  assert.equal(response.request().method(), "POST")
  assert(response.ok(), name + " " + response.status() + " " + body.code)
  assert(response.headers()["cache-control"]?.includes("no-store"))
  return body.data
}

async function capture(name: string) {
  await page.evaluate(() => document.fonts.ready)
  if (name.startsWith("recommendation")) {
    const source = preview.locator('a[href*="' + documentId + '#row-"]').first()
    await expect(source).toBeVisible()
    await expect.poll(async () => {
      const [row, actionBox] = await Promise.all([source.boundingBox(), confirm.boundingBox()])
      return row && actionBox && row.y + row.height <= actionBox.y
    }, { message: "Confirmation covers the quote" }).toBe(true)
    const scan = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze()
    const issues = scan.violations.map(({ id, nodes }) => ({ id, targets: nodes.map(n => n.target) }))
    writeFileSync(join(output, name + "-axe.json"), JSON.stringify(issues))
    assert.deepEqual(issues, [])
    await preview.screenshot({ path: join(output, name + ".png") })
  } else {
    await page.screenshot({ path: join(output, name + ".png"), fullPage: true })
  }
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), "Page overflow")
}

try {
  await page.addInitScript((locale) => {
    if (location.origin === "http://127.0.0.1:3180") localStorage.setItem("pm-language", locale)
  }, vi ? "vi" : "en")
  await page.goto(site + "/login")
  await page.getByRole("button", { name: vi ? "Đăng nhập SSO" : "Sign in with SSO" }).click()
  await page.waitForURL("http://127.0.0.1:8180/realms/pharmamatch/protocol/openid-connect/auth**")
  await page.locator("#username").fill("buyer")
  await page.locator("#password").fill(password)
  await page.locator("#kc-login").click()
  await page.getByRole("button", { name: "Hanoi Pharmacy" }).click()
  await page.waitForURL(site + "/settings")
  await page.goto(site + scope)

  const calculate = page.getByRole("button", { name: vi ? "Xem trước chọn nguồn" : "Preview sourcing" })
  const uncapped = await action<SourcingPlanPreview>(calculate, "preview")
  assert.equal(uncapped.strategy, "LOWEST_TOTAL_VND")
  assert.equal(uncapped.lines[0].proposedAllocations[0].allocatedPacks, 12)
  await expect(preview).toBeVisible()
  await page.locator('select[name="strategy"]').selectOption("LOWEST_LANDED_COST")
  await expect(preview).toHaveCount(0)
  await budget.fill("1")
  const empty = await action<SourcingPlanPreview>(calculate, "preview")
  assert.equal(empty.lines[0].unallocatedPacks, 12)
  await expect(preview).toBeVisible()
  await expect(confirm.filter({ visible: true }).and(page.locator(":enabled"))).toHaveCount(0)

  await budget.fill("950000")
  await expect(preview).toHaveCount(0)
  const plan = await action<SourcingPlanPreview>(calculate, "preview")
  assert.equal(plan.requestId, requestId)
  assert.equal(plan.budgetVnd, "950000")
  assert.equal(plan.remainingBudgetVnd, "16000")
  assert.equal(plan.totalVnd, "934000")
  assert.match(plan.recommendationHash ?? "", /^[a-f0-9]{64}$/)
  const [line] = plan.lines
  assert.equal(line.availableBaseUnits, "0")
  assert.equal(line.unallocatedPacks, 2)
  assert(line.warnings.includes("BUDGET_LIMIT"))
  const candidate = line.candidates.find((c) => c.offerId === offerId)
  assert.equal(candidate?.sourceDocumentId, documentId)
  assert(candidate?.sourceRowId)
  const [allocation] = line.proposedAllocations
  assert.equal(allocation.offerId, offerId)
  assert.equal(allocation.allocatedPacks, 10)
  await expect(page.getByTestId("sourcing-total")).toContainText(vi ? "934.000" : "934,000")
  await expect(confirm).toBeEnabled()
  assert.equal(plan.fastestTotalVnd, undefined)
  assert.equal(plan.savingsVnd, undefined)
  await expect(preview.getByTestId("basket-comparison")).toContainText(vi ? "Tiết kiệm dự kiến" : "Estimated savings")
  await expect(preview.getByTestId("demand-exposure")).toContainText(vi ? "hết hạn" : "expiring")
  await preview.getByTestId("quote-history").first().locator("summary").click()
  await expect(preview.getByTestId("quote-history").first()).toContainText(vi ? "Chưa có báo giá" : "No earlier")
  await capture("recommendation")
  const hrefToQuote = "/documents/" + documentId + "#row-" + candidate.sourceRowId
  const quote = preview.locator('a[href="' + hrefToQuote + '"]')
  const [detail] = await Promise.all([
    page.context().waitForEvent("page", { timeout: 20000 }),
    quote.click({ modifiers: ["ControlOrMeta"] }),
  ])
  await detail.waitForURL(site + hrefToQuote)
  const row = detail.locator("#row-" + candidate.sourceRowId)
  await expect(row).toBeFocused({ timeout: 15000 })
  await expect(row.locator("strong").first()).toBeInViewport()
  await detail.screenshot({ path: join(output, "source-row.png") })
  await detail.close()
  await page.setViewportSize({ width: 390, height: 844 })
  await capture("recommendation-mobile")
  await page.setViewportSize({ width: 1440, height: 930 })

  const result = await action<SourcingCommitResult>(confirm, "commit")
  assert.equal(result.purchaseOrders.length, 1)
  assert.equal(result.plan.recommendationHash, plan.recommendationHash)
  assert.equal(result.plan.totalVnd, plan.totalVnd)
  const [draft] = result.purchaseOrders
  assert.equal(draft.status, "DRAFT")
  assert.equal(draft.totalVnd, plan.totalVnd)
  const href = "/purchase-orders/" + draft.id
  await page.locator('a[href="' + href + '"]').first().click()
  await page.waitForURL(site + href)
  await expect(page.locator("main")).toContainText(draft.poNo)
  await capture("draft")
  assert.deepEqual(errors, [])
  console.log(JSON.stringify({
    requestId, documentId, offerId, sourceRowId: candidate.sourceRowId,
    offerRevisionId: allocation.offerRevisionId, planId: result.plan.id, orderId: draft.id,
    recommendationHash: plan.recommendationHash, totalVnd: plan.totalVnd, budgetVnd: plan.budgetVnd,
  }))
} catch (error) {
  if (page.url().startsWith(site + scope)) await page.screenshot({ path: join(output, "failed.png"), fullPage: true })
  throw error
} finally {
  await browser.close()
}
