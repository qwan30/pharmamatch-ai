import assert from "node:assert/strict"
import { mkdirSync, readFileSync, writeFileSync } from "node:fs"
import { parseEnv } from "node:util"
import { chromium, expect } from "@playwright/test"
import { AxeBuilder } from "@axe-core/playwright"

const [warehouse, request, lang] = process.argv.slice(2)
const password = parseEnv(readFileSync(".env.wp01", "utf8")).PM_USER_PASSWORD
assert(password && request && warehouse && ["en","vi"].includes(lang))
const out = "artifacts/verify/p2-p5/weekly/" + lang
mkdirSync(out, { recursive: true })
const site = "http://127.0.0.1:3180"
const t = (en: string, vi: string) => lang === "vi" ? vi : en
const browser = await chromium.launch()
try {
  const context = await browser.newContext({viewport:{width:1440,height:930}, reducedMotion:"reduce"})
  const page = await context.newPage()
  page.setDefaultTimeout(30000)
  const errors: string[] = []
  page.on("pageerror", error => errors.push(error.message))
  const button = (en:string,vi:string) => page.getByRole("button",{name:t(en,vi),exact:true})
  await page.addInitScript(locale => {
    if (location.origin === "http://127.0.0.1:3180") localStorage.setItem("pm-language",locale)
  },lang)
  await page.goto(site+"/login")
  await button("Sign in with SSO","Đăng nhập SSO").click()
  await page.locator("#username").fill("admin")
  await page.locator("#password").fill(password)
  await page.locator("#kc-login").click()
  await button("Hanoi Pharmacy","Hanoi Pharmacy").click()
  await page.waitForURL(site+"/settings")
  await page.goto(site+"/copilot")
  await page.getByLabel(t("New conversation","Hội thoại mới"),{exact:true}).fill("Weekly "+lang+" "+request.slice(0,8))
  await button("Create conversation","Tạo hội thoại").click()
  await page.getByText(t("Weekly purchasing plan","Kế hoạch mua hàng tuần"),{exact:true}).click()
  await page.getByLabel(t("Planning warehouse","Kho lập kế hoạch")).selectOption(warehouse)
  await page.getByLabel(t("Request scope","Phạm vi yêu cầu")).selectOption(request)
  await page.getByLabel(t("Goal","Mục tiêu")).selectOption("PROPOSE")
  await page.getByLabel(t("Method","Phương pháp")).selectOption(lang==="vi"?"M1":"D0")
  const action = button("Prepare a draft proposal","Chuẩn bị đề xuất nháp")
  const cap = page.getByLabel(t("Weekly budget (VND)", "Ngân sách tuần (VND)"))
  await cap.fill("0")
  await expect(action).toBeDisabled()
  await expect(page.getByText(t("Choose a Monday.", "Hãy chọn thứ Hai."))).toHaveCount(0)
  await expect(page.getByText(/Enter a whole amount|Nhập số nguyên/)).toBeVisible()
  await cap.fill("500000000")
  const week = page.locator('input[type="date"]').first()
  const initialWeek = await week.inputValue()
  await week.fill("2026-12-08")
  await expect(action).toBeDisabled()
  await expect(page.getByText(t("Choose a Monday.", "Hãy chọn thứ Hai."))).toBeVisible()
  await expect(page.getByText(/Enter a whole amount|Nhập số nguyên/)).toHaveCount(0)
  await week.fill(initialWeek)
  await action.click()
  const confirm = button("Confirm and create draft","Xác nhận tạo bản nháp")
  await expect(confirm).toBeVisible({timeout:50000})
  await page.reload()
  await expect(confirm).toBeVisible()
  await button("Recalculate this request","Tính lại yêu cầu này").click()
  await expect(page.getByText(t("Current total","Tổng hiện tại"),{exact:false})).toBeVisible()
  for (const width of [1440,375]) {
    await page.setViewportSize({width,height:900})
    await page.evaluate(() => document.fonts.ready)
    await page.screenshot({path:out+"/"+width+".png",fullPage:true})
    assert(await page.evaluate(() => document.documentElement.scrollWidth<=innerWidth+1))
    const audit=await new AxeBuilder({page}).withTags(["wcag2a","wcag2aa","wcag21a","wcag21aa"]).analyze()
    assert.deepEqual(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)]),[])
  }
  const handoff = page.getByRole("link",{name:new RegExp(t("Review in Buyer","Xem tại Mua hàng"))})
  await expect(handoff).toHaveAttribute("href","/purchase-requests/"+request)
  const [buyer] = await Promise.all([
    context.waitForEvent("page"), handoff.click({modifiers:["ControlOrMeta"]}),
  ])
  await buyer.waitForURL(site+"/purchase-requests/"+request)
  await buyer.close()
  const [confirmed] = await Promise.all([
    page.waitForResponse(r=>r.request().method()==="POST" && r.url().endsWith("/confirm")),confirm.click(),
  ])
  assert.equal(confirmed.status(),200)
  const orderId = (await confirmed.json()).data.purchaseOrderId
  const order = await page.request.get(site+"/api/master/purchase-orders/"+orderId,{headers:{"X-Tenant":"11111111-1111-4111-8111-111111111111"}})
  assert.equal(order.status(),200)
  const po = (await order.json()).data.purchaseOrder
  assert.equal(po.status,"DRAFT")
  assert.equal(po.sourceRequestId, request)
  writeFileSync(out+"/result.json",JSON.stringify({request,orderId,status:po.status,lang,errors}))
  assert.deepEqual(errors,[])
} finally {
  await browser.close()
}
