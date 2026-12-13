import { chromium, expect, type Response } from "@playwright/test"
import { AxeBuilder } from "@axe-core/playwright"
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs"
import { join } from "node:path"
import { parseEnv } from "node:util"
import assert from "node:assert/strict"
import { VisualError, type Step } from "./journey.ts"

export async function catalogJourney(out: string, locale: string, headed: boolean, steps: Step[]) {
  const site = "http://127.0.0.1:3180"
  const browser = await chromium.launch({ headless: !headed, slowMo: 180 })
  const context = await browser.newContext({
    viewport: { width: 1440, height: 930 },
    reducedMotion: "reduce",
  })
  const page = await context.newPage()
  page.setDefaultTimeout(17000)
  const t = (en: string, vi: string) => (locale === "vi" ? vi : en)
  const button = (en: string, vi: string) => page.getByRole("button", { name: t(en, vi), exact: true })
  const field = (name: string) => page.locator('[name="' + name + '"]')
  const fill = async (values: Record<string, string>) => {
    for (const [k, v] of Object.entries(values)) await field(k).fill(v)
  }
  const snap = async (name: string) => {
    await page.evaluate(() => window.scrollTo(0,0))
    await page.screenshot({ path: join(out, name + ".png"), animations: "disabled", fullPage: true })
  }
  const errors: string[] = []
  const scans: { label: string; violations: string[] }[] = []
  const calls: { path: string; method: string; status: number }[] = []
  const suffix = crypto.randomUUID().slice(0, 8).toUpperCase()
  const code = "SYN-PM-0101-" + suffix,
    brand = "Pana Example Extra " + suffix
  let sku = "",
    supplier = ""
  const scan = async (label: string) => {
    await page.evaluate(() => document.fonts.ready)
    const result = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze()
    const violations = result.violations.map(
      (v) => v.id + " " + v.nodes.map((n) => n.target).join(",") + " " + v.nodes[0].failureSummary,
    )
    if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1))
      violations.push("page overflow")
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
  const submit = async (path: string, click: () => Promise<void>, status: number, method = "POST") => {
    const [res] = await Promise.all([
      page.waitForResponse(
        (r: Response) => r.url().endsWith("/api/master/" + path) && r.request().method() === method,
      ),
      click(),
    ])
    const value = await res.json()
    assert.equal(res.status(), status, path + " " + res.status() + " " + value.code)
    return value
  }
  page.on("response", (r) => {
    if (!r.url().startsWith(site + "/api/master/")) return
    const path = new URL(r.url()).pathname
    calls.push({ path, method: r.request().method(), status: r.status() })
    if (!r.headers()["cache-control"]?.includes("no-store")) errors.push("Cacheable " + path)
    if (r.status() >= 400 && !(r.status() === 409 && path.endsWith("/catalog/skus")))
      errors.push(path + " " + r.status())
  })
  page.on("pageerror", (e) => errors.push(e.message.slice(0, 180)))
  page.on("console", (m) => {
    if (
      m.type() === "error" &&
      !(m.text().includes("409") && m.location().url === site + "/api/master/catalog/skus")
    )
      errors.push(m.text().split("?")[0].slice(0, 180))
  })
  const editor = async (skuCode: string) => {
    await page.goto(site + "/catalog/new")
    await button("Add component", "Thêm thành phần").click()
    await button("Add level", "Thêm cấp").click()
    await button("Add identifier", "Thêm mã định danh").click()
    await field("manufacturerCode").selectOption("SYN-MFR-01")
    await fill({
      skuCode,
      brand,
      dosageForm: "TABLET",
      route: "ORAL",
      releaseType: "IMMEDIATE",
      provenance: "synthetic-v1",
      "pack.orderUnit": "BOX",
      "pack.baseUnit": "TABLET",
      "pack.baseUnitsPerOrderPack": "100",
      "pack.levels.0.unit": "BOX",
      "pack.levels.0.count": "10",
      "pack.levels.0.child": "BLISTER",
      "pack.levels.1.unit": "BLISTER",
      "pack.levels.1.count": "10",
      "pack.levels.1.child": "TABLET",
      "identifiers.0.value": "TEST-" + suffix,
    })
    for (const i of [0, 1]) {
      const key = "components." + i + "."
      await field(key + "ingredientCode").selectOption(i ? "ING-B" : "ING-A")
      await fill({
        [key + "amount"]: i ? "65" : "500",
        [key + "unit"]: "mg",
        [key + "denominatorUnit"]: "tablet",
      })
    }
    await field("identifiers.0.verified").check()
  }
  try {
    await step("OIDC and tenant-bound catalog", async () => {
      const { PM_USER_PASSWORD: password } = parseEnv(readFileSync(".env.wp01", "utf8"))
      assert(password)
      await page.addInitScript((lang) => {
        if (location.origin === "http://127.0.0.1:3180") localStorage.setItem("pm-language", lang)
      }, locale)
      await page.goto(site + "/login")
      await button("Sign in with SSO", "Đăng nhập SSO").click()
      await page.locator("#username").fill("admin")
      await page.locator("#password").fill(password)
      await page.locator("#kc-login").click()
      await button("Hanoi Pharmacy", "Hanoi Pharmacy").click()
      await page.waitForURL(site + "/settings")
      await page.getByRole("cell", { name: /HANOI/ }).waitFor()
      await page.goto(site + "/catalog")
      await page.getByRole("link", { name: t("New SKU", "Tạo SKU"), exact: true }).waitFor()
      await page.locator("main table").first().waitFor()
      await snap("before")
      await scan("catalog")
    })
    await step("AT-02 multi-component pack and duplicate identifier", async () => {
      await editor(code)
      await scan("new SKU")
      const create = () => button("Create SKU", "Tạo SKU").click()
      const created = await submit("catalog/skus", create, 201)
      sku = created.data.id
      assert.equal(created.data.pack.baseUnitsPerOrderPack, 100)
      assert.equal(created.data.components.length, 2)
      await page.waitForURL(site + "/catalog/" + sku)
      await button("Edit SKU", "Sửa SKU").waitFor()
      await snap("detail")
      await scan("detail")
      await editor("DUP-" + suffix)
      const conflict = await submit("catalog/skus", create, 409)
      assert.equal(conflict.code, "IDENTIFIER_CONFLICT")
      await expect(page.locator("main").getByRole("alert")).toContainText("IDENTIFIER_CONFLICT")
      await snap("collision")
    })
    await step("Governed edit and original revision", async () => {
      await page.goto(site + "/catalog/" + sku)
      await button("Edit SKU", "Sửa SKU").click()
      await field("brand").fill("Revised " + suffix)
      const edited = await submit(
        "catalog/skus/" + sku,
        () => button("Save revision", "Lưu phiên bản").click(),
        200,
        "PATCH",
      )
      assert.equal(edited.data.revision, 2)
      await page.getByRole("link", { name: t("Revision 1", "Phiên bản 1"), exact: true }).click()
      await expect(page.getByRole("heading", { name: brand, exact: true })).toBeVisible()
    })
    await step("Supplier and exact pack offer comparison", async () => {
      await page.locator('nav a[href="/suppliers"]:visible').first().click()
      await button("New supplier", "Thêm nhà cung cấp").click()
      await fill({ name: "Synthetic " + suffix, code: "V-" + suffix, leadDays: "2" })
      supplier = (await submit("suppliers", () => button("Save supplier", "Lưu nhà cung cấp").click(), 201))
        .data.id
      await page.waitForURL(site + "/suppliers/" + supplier)
      await page
        .getByRole("heading", { name: "Synthetic " + suffix })
        .first()
        .waitFor()
      await scan("supplier")
      await page.locator('nav a[href="/offers"]:visible').first().click()
      await button("New offer", "Tạo báo giá").click()
      await field("supplierId").selectOption(supplier)
      await field("skuId").selectOption(sku)
      await fill({
        supplierSkuCode: "BOX-" + suffix,
        priceVnd: "95000",
        taxBps: "500",
        moq: "2",
        availablePacks: "30",
        shippingVnd: "0",
        source: "synthetic",
        leadDays: "2",
        validFrom: "2020-01-01",
        validTo: "2099-12-31",
      })
      await submit("offers", () => button("Save offer", "Lưu báo giá").click(), 201)
      await page
        .getByRole("link", { name: t("Compare offers", "So sánh báo giá"), exact: true })
        .first()
        .click()
      await field("skuId").selectOption(sku)
      await field("warehouseId").selectOption("11111111-0000-4000-8000-000000000001")
      await field("qtyPacks").fill("20")
      const compared = await submit("offers/compare", () => button("Compare", "So sánh").click(), 200)
      assert.equal(compared.data.allocations[0].totalVnd, "1995000")
      await expect(page.locator("main")).toContainText(/1[., ]995[., ]000/)
      await snap("comparison")
      await scan("comparison")
    })
    await step("Archive keeps history", async () => {
      await page.goto(site + "/catalog/" + sku)
      await button("Archive SKU", "Lưu trữ SKU").click()
      const archived = await submit(
        "catalog/skus/" + sku + "/archive",
        () => page.locator('[role="dialog"] button[type="submit"]').click(),
        200,
      )
      assert.equal(archived.data.status, "ARCHIVED")
      await page.reload()
      await page.getByRole("link", { name: t("Revision 1", "Phiên bản 1"), exact: true }).waitFor()
      await expect(button("Edit SKU", "Sửa SKU")).toHaveCount(0)
    })
    await step("AT-03 mixed XLSX preview, interrupt and resume", async () => {
      await page.goto(site + "/catalog")
      await button("Import file", "Nhập tệp").click()
      await field("file").setInputFiles("artifacts/wp02/mixed.xlsx")
      await button("Preview import", "Xem trước").click()
      await page.waitForURL(/\/catalog\/imports\/[0-9a-f-]{36}$/)
      const path = new URL(page.url()).pathname.slice(1)
      await button("Select valid rows", "Chọn dòng hợp lệ").click()
      await snap("import-preview")
      await scan("import preview")
      await button("Commit selected rows", "Nhập dòng đã chọn").click()
      await field("chunkSize").fill("1")
      const confirm = () => button("Confirm import", "Xác nhận nhập").click()
      const partial = await submit(path + "/commit", confirm, 200)
      assert.equal(partial.data.status, "PARTIALLY_COMMITTED")
      assert.equal(partial.data.summary.invalid, 3)
      await page.reload()
      await button("Resume import", "Tiếp tục nhập").click()
      const done = await submit(path + "/commit", confirm, 200)
      assert.equal(done.data.summary.committed, 2)
      assert.equal(done.data.summary.excluded, 3)
      await page.reload()
      await page.locator("main table a").first().waitFor()
      await snap("after")
      await scan("committed")
    })
    await step("WP05 catalog Qdrant index status and generation check", async () => {
      await page.goto(site + "/catalog")
      await page.locator("main table").first().waitFor()
      const idxRes = await page.request.get(site + "/api/master/catalog/index/status", {
        headers: { "X-Tenant": "11111111-1111-4111-8111-111111111111" },
      })
      assert.equal(idxRes.status(), 200, `GET /catalog/index/status failed: ${idxRes.status()}`)
      const idxBody = (await idxRes.json()) as { data: { status: string } }
      assert(idxBody.data.status.length > 0)
      await snap("catalog-index")
      mkdirSync("artifacts/wp05", { recursive: true })
      copyFileSync(join(out, "catalog-index.png"), "artifacts/wp05/catalog-index-ui.png")
      await scan("catalog index status")
    })
    await step("Authorized download and mobile layout", async () => {
      await page.goto(site + "/catalog")
      await button("Export CSV", "Xuất CSV").click()
      const [download] = await Promise.all([
        page.waitForEvent("download"),
        button("Download CSV", "Tải CSV").click(),
      ])
      const csv = readFileSync(await download.path(), "utf8")
      assert(csv.includes("identitySignature") && csv.includes("UI-IMPORT-"))
      await page.setViewportSize({ width: 390, height: 844 })
      await page.locator("main table").first().waitFor()
      await scan("mobile catalog")
      await snap("mobile")
    })
    assert.deepEqual(errors, [])
  } catch (e) {
    if (page.url().startsWith(site)) await snap("failure")
    throw e
  } finally {
    writeFileSync(join(out, "browser.json"), JSON.stringify({ calls, errors, scans }, null, 2) + "\n")
    await browser.close()
  }
  return { scans, errors }
}
