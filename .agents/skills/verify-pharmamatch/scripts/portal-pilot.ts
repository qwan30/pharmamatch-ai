import assert from "node:assert/strict"
import { execFileSync } from "node:child_process"
import { mkdirSync, readFileSync, writeFileSync } from "node:fs"
import { join } from "node:path"
import { parseEnv } from "node:util"
import { AxeBuilder } from "@axe-core/playwright"
import { chromium, expect, type Page } from "@playwright/test"

const [invoice, locale = "en", output = "artifacts/verify/p2-p5/p5-" + locale] = process.argv.slice(2)
assert(invoice && /^[a-f\d-]{36}$/.test(invoice))
const { PM_USER_PASSWORD: password } = parseEnv(readFileSync(".env.wp01", "utf8"))
assert(password)
const site = "http://127.0.0.1:3180"
const vi = locale === "vi"
const tag = crypto.randomUUID()
const png = execFileSync(process.platform === "win32" ? "py" : "python3", [
  ...(process.platform === "win32" ? ["-3.12"] : []), "-c",
  "import sys; from tests.wp03_helpers import make_clean_png; sys.stdout.buffer.write(make_clean_png(sys.argv[1]))",tag,
])
mkdirSync(output, { recursive: true })
const browser = await chromium.launch()
const errors: string[] = []
async function login(user: string) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 930 }, reducedMotion: "reduce" })
  const page = await context.newPage()
  page.setDefaultTimeout(30000)
  page.on("pageerror", e => errors.push(e.message))
  await page.addInitScript(lang => {
    if (location.origin === "http://127.0.0.1:3180") localStorage.setItem("pm-language", lang)
  },locale)
  await page.goto(site + "/login")
  await page.getByRole("button",{name: vi ? "Đăng nhập SSO" : "Sign in with SSO"}).click()
  await page.waitForURL("http://127.0.0.1:8180/realms/pharmamatch/protocol/openid-connect/auth**")
  await page.locator("#username").fill(user)
  await page.locator("#password").fill(password!)
  await page.locator("#kc-login").click()
  await page.getByRole("button",{name:"Hanoi Pharmacy"}).click()
  await page.waitForURL(site + (user === "portal1" ? "/documents" : "/settings"))
  return page
}
async function capture(page: Page,name: string) {
  for (const width of [1440,390]){
    await page.setViewportSize({width,height:930})
    await page.evaluate(() => document.fonts.ready)
    await page.screenshot({path:join(output,name+"-"+width+".png"),fullPage:true})
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),name+" overflow")
    const scan = await new AxeBuilder({page}).include('[data-testid="' + name + '"]')
      .withTags(["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa"]).analyze()
    const issues = scan.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])
    writeFileSync(join(output,name+"-"+width+".json"),JSON.stringify(issues))
    assert.deepEqual(issues,[])
  }
  await page.setViewportSize({width:1440,height:930})
}
try {
  const supplier = await login("portal1")
  const panel = supplier.getByTestId("supplier-portal")
  await panel.locator('[name="externalId"]').fill(tag)
  await panel.locator('[name="supplierCode"]').fill("SYN-PORTAL-2")
  await panel.locator('[type="file"]').setInputFiles({buffer:png,name:"synthetic.png",mimeType:"image/png"})
  const [response] = await Promise.all([
    supplier.waitForResponse(r=>r.request().method()==="POST" && r.url().endsWith("/portal-deliveries")),
    panel.locator('[type="submit"]').click(),
  ])
  assert.equal(response.status(),201)
  const row = (await response.json()).data
  assert.equal(row.status,"HELD")
  assert.equal(row.supplierCode,"SYN-PORTAL-1")
  await supplier.reload()
  const delivery = panel.locator("article").filter({hasText:tag})
  await expect(delivery).toContainText(vi?"Chờ duyệt":"Awaiting review")
  await capture(supplier,"supplier-portal")
  const admin = await login("admin")
  await admin.goto(site+"/review")
  const review = admin.getByTestId("delivery-reviews").locator("article").filter({hasText:tag})
  await review.locator("select").selectOption("RELEASE")
  await review.locator("input").fill("Verified synthetic account " + tag)
  await capture(admin,"delivery-reviews")
  await review.locator('[type="submit"]').click()
  await expect(review).toHaveCount(0)
  await supplier.reload()
  await expect(delivery).toContainText("Verified synthetic account")
  await admin.goto(site+"/invoices/"+invoice)
  const pilot = admin.getByTestId("invoice-pilot")
  await pilot.locator('[name="reason"]').fill("Test failure")
  await pilot.locator('[name="simulateFailure"]').check()
  await pilot.locator('[type="submit"]').click()
  await expect(pilot).toContainText(vi?"Lỗi mô phỏng":"Simulated failure")
  await capture(admin,"invoice-pilot")
  await pilot.locator('[name="reason"]').fill("Test recovery")
  await pilot.locator('[type="submit"]').click()
  await expect(pilot).toContainText(vi?"Đã xác nhận nội bộ":"Acknowledged locally")
  await admin.reload()
  await expect(pilot).toContainText(vi?"Số lần thử 2":"Attempts 2")
  await expect(pilot.locator("form")).toHaveCount(0)
  assert.deepEqual(errors,[])
  writeFileSync(join(output,"journey.json"),JSON.stringify({tag,locale,invoice,document:row.id,errors}))
} finally {
  await browser.close()
}
