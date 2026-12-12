import { test, expect, type Page } from "@playwright/test"
import { mkdirSync } from "node:fs"
import { join } from "node:path"

async function capture(page: Page, locale: string, screen: string, widths = [1440, 375]) {
  const folder = join(process.cwd(), "../../artifacts/frontend/screens", locale)
  mkdirSync(folder, { recursive: true })
  await page.evaluate(() => document.fonts.ready)
  for (const width of widths) {
    await page.setViewportSize({
      width,
      height: width === 768 ? 1024 : width === 375 ? 812 : width === 1024 ? 768 : width === 1280 ? 800 : 900,
    })
    await page.evaluate(() => document.fonts.ready)
    const file = join(folder, screen + "-" + width + ".png")
    const first = await page.screenshot({ path: file, animations: "disabled", caret: "hide" })
    const second = await page.screenshot({ animations: "disabled", caret: "hide" })
    expect(first.equals(second), file + " changed between captures").toBe(true)
  }
}
for (const lang of ["en", "vi"]) {
  test("visual stability for the eight workspaces · " + lang, async ({ page }) => {
    test.setTimeout(160000)
    await page.clock.setFixedTime(new Date("2026-12-12T09:00:00+07:00"))
    await page.addInitScript((l) => localStorage.setItem("pm-language", l), lang)
    const visit = async (path: string) => {
      await page.goto(path)
      await expect(page.locator("main h1").first()).toBeVisible()
      await expect(page.locator("html")).toHaveAttribute("lang", lang)
    }
    const byName = (en: string, vi: string) =>
      page.getByRole("button", { name: lang === "vi" ? vi : en, exact: true }).first()
    await visit("/approvals")
    await capture(page, lang, "pending", [1440, 768, 375])
    await byName("Approve", "Phê duyệt").click()
    await expect(page.getByRole("dialog")).toBeVisible()
    await capture(page, lang, "decision", [1440, 768, 375])
    await page.keyboard.press("Escape")
    await page.locator(".ap-toolbar input").fill("NO-SUCH-RECORD")
    await expect(page.locator(".empty")).toBeVisible()
    await capture(page, lang, "empty", [1440, 768, 375])
    await visit("/catalog")
    await capture(page, lang, "catalog", [1440, 1024, 375])
    await visit("/documents/DOC-1001/review?row=3")
    await expect(page.getByTestId("conflict-reason")).toBeVisible()
    await capture(page, lang, "conflict", [1440, 1280, 375])
    await visit("/purchase-requests/PR-1001/sourcing")
    await page.locator('input[aria-label$="OFF-1001"]').fill("12")
    await page.locator('input[aria-label$="OFF-1009"]').fill("8")
    await capture(page, lang, "sourcing", [1440])
    await visit("/invoices/INV-1001")
    await capture(page, lang, "discrepancy")
    await byName("Correct invoice", "Điều chỉnh hóa đơn").click()
    await page.locator("main input[type=number]").last().fill("95000")
    await page.locator("textarea[name=reason]").fill("EXAMPLE-CR-01")
    await byName("Save correction", "Lưu điều chỉnh").click()
    await byName("Reconcile", "Đối soát").click()
    await expect(byName("Accept invoice", "Chấp nhận hóa đơn")).toBeEnabled()
    await capture(page, lang, "reconciled")
    await visit("/copilot")
    await page
      .locator("textarea")
      .fill(
        lang === "vi"
          ? "Tạo đơn nháp 20 hộp SYN-PM-0101 · OFF-1001"
          : "Draft an order for 20 packs of SYN-PM-0101 · OFF-1001",
      )
    await byName("Send question", "Gửi câu hỏi").click()
    await expect(byName("Confirm draft", "Xác nhận đơn nháp")).toBeVisible()
    await capture(page, lang, "proposal")
    await byName("Confirm draft", "Xác nhận đơn nháp").click()
    await byName("Create draft", "Tạo đơn nháp").click()
    await expect(page).toHaveURL(/purchase-orders\/PO-/)
    await byName("Submit for approval", "Gửi phê duyệt").click()
    await page
      .getByRole("dialog")
      .getByRole("button", { name: lang === "vi" ? "Gửi phê duyệt" : "Submit for approval", exact: true })
      .click()
    await expect(page.getByRole("dialog")).not.toBeVisible()
    await visit("/approvals?q=PO-1045")
    await expect(page.locator("article .notice")).toContainText(
      lang === "vi" ? "người phê duyệt khác" : "Another approver",
    )
    await expect(page.locator("article .btn-approve")).toHaveCount(0)
    await capture(page, lang, "self-blocked", [1440, 768, 375])
    await visit("/operations/evaluations")
    await byName("Run evaluation", "Chạy đánh giá").click()
    await expect(page.locator("main")).toContainText("EVAL-1001")
    await capture(page, lang, "evaluations", [1440])
    await visit("/inventory/lots")
    await capture(page, lang, "lots", [1440])
  })
}
