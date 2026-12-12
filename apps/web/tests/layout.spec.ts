import { test, expect } from "@playwright/test"
import { assertWcag22AA } from "./a11y/wcag22-gate"
import { mkdirSync } from "node:fs"
import { join } from "node:path"

const groups = {
  workspace: [
    "/dashboard",
    "/approvals",
    "/purchase-requests",
    "/purchase-requests/PR-1001",
    "/purchase-requests/PR-1001/sourcing",
    "/purchase-orders",
    "/purchase-orders/new",
    "/purchase-orders/PO-1039",
    "/receipts",
    "/receipts/RCV-1001",
  ],
  records: [
    "/documents",
    "/documents/DOC-1001",
    "/documents/DOC-1001/review?row=2",
    "/review",
    "/review/DOC-1001-3",
    "/catalog",
    "/catalog/new",
    "/catalog/SYN-PM-0101",
    "/offers",
    "/offers/compare",
    "/suppliers",
    "/suppliers/SUP-1001",
  ],
  stock: [
    "/inventory",
    "/inventory/lots",
    "/inventory/movements",
    "/inventory/adjustments",
    "/inventory/returns",
    "/invoices",
    "/invoices/INV-1001",
    "/receipts/new?order=PO-1039",
    "/invoices/new?order=PO-1038",
  ],
  insights: [
    "/copilot",
    "/operations/jobs",
    "/operations/evaluations",
    "/reports",
    "/audit",
    "/settings",
    "/select-organization",
    "/login",
    "/invite",
  ],
}
const featureRoutes = [
  "/inventory/lots",
  "/purchase-requests/PR-1001/sourcing",
  "/approvals",
  "/documents/DOC-1001/review?row=2",
  "/catalog",
  "/copilot",
  "/operations/evaluations",
  "/invoices/INV-1001",
  "/dashboard",
]
for (const [name, routes] of Object.entries(groups)) {
  for (const lang of ["en", "vi"]) {
    test("responsive " + name + " " + lang, async ({ page }) => {
      test.setTimeout(240000)
      const errors: string[] = []
      page.on("pageerror", (e) => errors.push(e.message))
      page.on("console", (m) => {
        if (m.type() === "error") errors.push(m.text().slice(0, 170))
      })
      await page.addInitScript((locale) => localStorage.setItem("pm-language", locale), lang)
      for (const route of routes) {
        await page.goto(route, { waitUntil: "domcontentloaded" })
        await expect(page.locator("main h1").first(), route).toBeVisible()
        await expect(page.locator("html")).toHaveAttribute("lang", lang)
        await expect(page.locator("main")).not.toContainText(/Unable to open this view|Workspace unavailable/)
        await page.evaluate(() => document.fonts.ready)
        expect(await page.evaluate(() => document.fonts.check('14px "Inter Variable"'))).toBe(true)
        for (const width of [375, 768, 1024, 1280, 1440, 1920]) {
          await page.setViewportSize({ width, height: width === 375 ? 812 : 900 })
          await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => resolve())))
          const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
          expect.soft(overflow, route + " " + width + " " + lang).toBeLessThanOrEqual(1)
          if (featureRoutes.includes(route) && [375, 1440].includes(width)) {
            const dir = join(process.cwd(), "../../artifacts/frontend", lang)
            mkdirSync(dir, { recursive: true })
            await page.screenshot({
              path: join(dir, route.slice(1).replace(/[^a-z0-9-]/gi, "-") + "-" + width + ".png"),
              animations: "disabled",
            })
          }
        }
      }
      expect(errors).toEqual([])
    })
  }
}
for (const width of [375, 1440])
  for (const lang of ["vi", "en"]) {
    test("accessibility " + width + " " + lang, async ({ page }) => {
      test.setTimeout(240000)
      await page.addInitScript((locale) => localStorage.setItem("pm-language", locale), lang)
      await page.setViewportSize({ width, height: 900 })
      for (const route of [
        ...featureRoutes,
        "/settings",
        "/documents",
        "/inventory",
        "/purchase-orders/PO-1039",
        "/reports",
        "/login",
      ]) {
        await page.goto(route)
        await expect(page.locator("main h1").first(), route).toBeVisible()
        await assertWcag22AA(page, route)
      }
    })
  }
