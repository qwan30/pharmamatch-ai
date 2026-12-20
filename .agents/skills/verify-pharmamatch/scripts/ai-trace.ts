import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { join } from "node:path"
import { expect, type Page } from "@playwright/test"

export async function verifyAiTrace(
  page: Page, out: string, site: string,
  viewport: { width: number; height: number },
  scan: (name: string) => Promise<void>,
) {
  const { document, job, request, secret } = JSON.parse(readFileSync(join(out, "trace-case.json"), "utf8")) as Record<string, string>
  const inbox = site + "/operations/jobs"
  const trace = page.getByTestId("trace-result")
  const find = async (kind: string, id: string) => {
    await page.getByTestId("trace-kind").selectOption(kind)
    await page.getByTestId("trace-id").fill(id)
    const response = page.waitForResponse(r => {
      const u = new URL(r.url())
      return u.pathname === "/api/master/ai/trace" && u.searchParams.get("kind") === kind && u.searchParams.get("id") === id
    })
    await page.getByTestId("trace-submit").click()
    const result = await response
    assert.equal(result.status(), 200)
    assert.match(result.headers()["cache-control"], /no-store/)
    assert.equal((await result.json()).data.entityId, document)
    await expect(trace).toHaveAttribute("data-entity-id", document)
  }

  await page.setViewportSize(viewport)
  await page.goto(inbox)
  await find("document", document)
  await expect(trace.getByTestId("trace-job")).toHaveCount(3)
  await expect(trace.getByTestId("trace-stage").and(page.locator('[data-stage="EXTRACTION"]'))).toHaveAttribute("data-status", "SUCCEEDED")
  await expect(trace.getByTestId("trace-stage").and(page.locator('[data-stage="EMBEDDING"]'))).toHaveAttribute("data-status", "SKIPPED")
  await expect(trace.getByTestId("trace-usage")).toContainText("800 / 220")
  await expect(trace).toContainText("25%")
  await expect(trace).toContainText("$0.000030")
  assert(!(await trace.textContent())?.includes(secret))
  const row = trace.getByTestId("trace-row").and(page.locator('[data-ordinal="1"]'))
  await row.locator("summary").click()
  await expect(row).toContainText(/Check the quantity|Kiểm tra số lượng/)
  await scan("ai-trace-desktop")

  await page.goto(inbox)
  await find("request", request)
  const requestIDs = trace.getByTestId("trace-request-ids")
  await requestIDs.locator("..").locator("summary").click()
  await expect(requestIDs).toContainText(request)
  await page.goto(inbox + "/" + job)
  await page.getByTestId("trace-link").click()
  await expect(trace).toHaveAttribute("data-entity-id", document)
  await expect(page.getByTestId("trace-kind")).toHaveValue("job")
  await page.setViewportSize({ width: 375, height: 812 })
  await scan("ai-trace-mobile")
}
