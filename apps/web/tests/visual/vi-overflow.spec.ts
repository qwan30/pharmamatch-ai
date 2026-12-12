import { test, expect } from "@playwright/test"
import type { Workspace } from "@/lib/model"

test("Vietnamese diacritics, long product identity and large VND totals at all widths and zoom levels", async ({
  page,
}) => {
  await page.addInitScript(() => localStorage.setItem("pm-language", "vi"))
  await page.route("**/api/workspace", async (route) => {
    const response = await route.fetch()
    const body = await response.json()
    const w = body.data as Workspace
    const product = w.products[0]
    product.name =
      "AMOXICILLIN + CLAVULANIC ACID EXAMPLE 875MG/125MG - CÔNG TY DƯỢC PHẨM SYNTHETIC ALPHA VIỆT NAM"
    product.strength = "875 mg + 125 mg"
    product.pack = "Hộp 10 vỉ × 10 viên nén bao phim giải phóng kéo dài"
    w.members[1].name = "Nguyễn Phương Thảo - Trưởng nhóm Phê duyệt"
    w.orders[0].title = "Đề nghị mua sắm dược phẩm Quý IV"
    w.orders[0].total = 999999999000
    await route.fulfill({ response, json: body })
  })
  for (const [route, id] of [
    ["/approvals", "exact-total-vnd"],
    ["/catalog", "sku-pack"],
    ["/documents/DOC-1001/review?row=3", "conflict-reason"],
  ]) {
    await page.goto(route)
    await expect(page.getByTestId(id).first()).toBeVisible()
    if (route === "/catalog") await expect(page.getByTestId("sku-strength").first()).toBeVisible()
    if (route === "/approvals") await expect(page.getByText("999.999.999.000 ₫").first()).toBeVisible()
    await page.evaluate(() => document.fonts.ready)
    for (const width of [375, 768, 1024, 1280, 1440, 1920, 640, 320]) {
      await page.setViewportSize({ width, height: width === 320 ? 230 : 840 })
      await page.evaluate(
        () =>
          new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))),
      )
      const issues = await page.evaluate(() => {
        const failures: string[] = []
        const html = document.documentElement
        if (html.scrollWidth > html.clientWidth) failures.push("page overflow " + html.scrollWidth)
        const body = getComputedStyle(document.body)
        if (parseFloat(body.lineHeight) / parseFloat(body.fontSize) < 1.35) failures.push("line height")
        for (const el of document.querySelectorAll<HTMLElement>("button,h1,h2,h3,.badge,td,th,[data-testid]")) {
          if (!el.getClientRects().length) continue
          const style = getComputedStyle(el)
          if (style.overflowY === "hidden" && el.scrollHeight > el.clientHeight + 1)
            failures.push("height " + el.textContent?.slice(0, 40))
          if (el.dataset.testid && el.clientWidth && el.scrollWidth > el.clientWidth + 1)
            failures.push("width " + el.dataset.testid)
        }
        return failures
      })
      expect.soft(issues, route + " at " + width + " CSS px").toEqual([])
    }
  }
})
