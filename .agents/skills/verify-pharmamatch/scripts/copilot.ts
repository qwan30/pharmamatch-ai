import assert from "node:assert/strict"
import { execFileSync } from "node:child_process"
import { createHash, randomUUID } from "node:crypto"
import { readFileSync, writeFileSync } from "node:fs"
import { join } from "node:path"
import { parseEnv } from "node:util"
import { AxeBuilder } from "@axe-core/playwright"
import { chromium, expect } from "@playwright/test"
import { VisualError, type Step } from "./journey.ts"

import { verifyAiTrace } from "./ai-trace.ts"

const site = "http://127.0.0.1:3180"
const exportPath = "/api/master/exports"
const desktop = { width: 1920, height: 1080 }
const mobile = { width: 375, height: 812 }
const tenant = "11111111-1111-4111-8111-111111111111"

function checkIsolation() {
  const sql = `
    SELECT json_build_object(
      'forced', (SELECT count(*) FROM pg_class WHERE relnamespace = 'public'::regnamespace
        AND relrowsecurity AND relforcerowsecurity AND relname IN
        ('copilot_threads','copilot_messages','copilot_tool_runs','action_proposals','report_exports')),
      'unattached_successes', (SELECT count(*) FROM report_exports e
        JOIN jobs j ON e.tenant_id = j.tenant_id AND e.job_id = j.id
        WHERE j.state = 'SUCCEEDED' AND e.expires_at > now() AND (e.sha256 IS NULL OR e.object_key IS NULL)),
      'unsafe_roles', (SELECT count(*) FROM pg_roles
        WHERE rolname IN ('pharmamatch_app','pharmamatch_login') AND (rolbypassrls OR rolsuper))
    )`
  const raw = execFileSync("docker", [
    "compose", "-p", process.env.PM_COMPOSE_PROJECT ?? "pmwp01", "--env-file", ".env.wp01", "exec", "-T", "postgres",
    "psql", "-U", "postgres", "-d", "pharmamatch", "-v", "ON_ERROR_STOP=1", "-Atc", sql,
  ], { encoding: "utf8", windowsHide: true })
  const result = JSON.parse(raw)
  assert.deepEqual(result, { forced: 5, unattached_successes: 0, unsafe_roles: 0 })
  return result
}

export async function copilotJourney(out: string, locale: "vi" | "en", headed: boolean, steps: Step[]) {
  const { PM_USER_PASSWORD: password } = parseEnv(readFileSync(".env.wp01", "utf8"))
  assert(password)
  const browser = await chromium.launch({ headless: !headed })
  const context = await browser.newContext({ viewport: desktop, reducedMotion: "reduce" })
  const page = await context.newPage()
  page.setDefaultTimeout(25000)
  const t = (en: string, vi: string) => locale === "vi" ? vi : en
  const button = (en: string, vi: string) => page.getByRole("button", { name: t(en, vi), exact: true })
  const errors: string[] = []
  const calls: { method: string; path: string; status: number }[] = []
  const scans: { label: string; violations: string[] }[] = []
  const save = (name: string, data: unknown) => writeFileSync(join(out, name + ".json"), JSON.stringify(data, null, 2) + "\n")
  const snap = (name: string) => page.screenshot({ path: join(out, name + ".png"), fullPage: true, animations: "disabled" })
  const scan = async (name: string) => {
    await page.evaluate(() => document.fonts.ready)
    await snap(name)
    const audit = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze()
    const violations = audit.violations.map(v => v.id + " " + v.nodes.map(n => n.target).join(",") + " " + v.nodes[0].failureSummary)
    if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1)) violations.push("page overflow")
    scans.push({ label: name, violations })
    if (violations.length) throw new VisualError(violations.join("; "))
  }
  const step = async (name: string, action: () => Promise<void>) => {
    const start = Date.now()
    let status = "failed"
    try {
      await action()
      status = "passed"
    } finally {
      steps.push({ name, status, ms: Date.now() - start })
      console.log(name, status)
    }
  }
  page.on("pageerror", error => errors.push(error.name))
  page.on("console", message => {
    if (message.type() === "error") errors.push(message.text().replace(/\/api\/storage\/download\/\S+/g, "[download]").slice(0, 160))
  })
  page.on("response", response => {
    const url = new URL(response.url())
    if (url.origin !== site || !url.pathname.startsWith("/api/")) return
    const path = url.pathname.startsWith("/api/storage/download/") ? "/api/storage/download/[redacted]" : url.pathname
    calls.push({ method: response.request().method(), path, status: response.status() })
  })

  try {
    await step("Sign in via OIDC and open procurement reports", async () => {
      await page.addInitScript(lang => {
        if (location.origin === "http://127.0.0.1:3180") localStorage.setItem("pm-language", lang)
      }, locale)
      await page.goto(site + "/login")
      await button("Sign in with SSO", "Đăng nhập SSO").click()
      await page.locator("#username").fill("admin")
      await page.locator("#password").fill(password)
      await page.locator("#kc-login").click()
      await button("Hanoi Pharmacy", "Hanoi Pharmacy").click()
      await page.waitForURL(site + "/settings")
      await page.goto(site + "/reports/procurement")
      await expect(page.getByRole("heading", { name: t("Procurement activity", "Hoạt động mua hàng") })).toBeVisible()
    })

    const supplier = page.locator("select[name=supplierId]")
    const fixture = supplier.locator("option").filter({ hasText: /^=1\+1 [0-9A-F]{8}$/ }).first()
    const name = await fixture.innerText()
    const supplierId = await fixture.getAttribute("value")
    assert(supplierId)
    const sku = "EXP-" + name.slice(5)
    await step("Keep supplier, status and date filters from the report through export", async () => {
      await supplier.selectOption(supplierId)
      await page.locator("select[name=status]").selectOption("DRAFT")
      const filtered = page.waitForResponse(response => {
        const url = new URL(response.url())
        return url.pathname === "/api/master/reports/procurement" && url.searchParams.get("supplierId") === supplierId && url.searchParams.get("status") === "DRAFT"
      })
      await button("Apply filters", "Áp dụng bộ lọc").click()
      const response = await filtered
      assert.equal(response.status(), 200)
      const { data } = await response.json()
      assert.equal(data.orders, 1)
      await expect(page.getByText(t("Orders created", "Đơn hàng đã tạo"), { exact: true }).locator("..").locator("dd")).toHaveText("1")
      await scan("before")
      await page.getByRole("link", { name: t("Export purchase orders", "Xuất đơn mua hàng") }).click()
      await expect(page).toHaveURL(/\/exports\?/)
      await expect(supplier).toHaveValue(supplierId)
      await expect(page.locator("select[name=status]")).toHaveValue("DRAFT")
      await expect(page.locator("input[name=startDate]")).toHaveValue(data.startDate)
      await expect(page.locator("input[name=endDate]")).toHaveValue(data.endDate)
    })

    await step("Generate CSV, redeem the new export and verify the simulation banner and formula escape", async () => {
      const submitted = page.waitForResponse(r => new URL(r.url()).pathname === exportPath && r.request().method() === "POST")
      await button("Create export", "Tạo tệp xuất").click()
      const result = await submitted
      assert.equal(result.status(), 202)
      const { data: created } = await result.json()
      assert.equal(created.filters.supplierId, supplierId)
      assert.equal(created.filters.status, "DRAFT")
      assert.equal(created.filters.format, "CSV")
      let cursor = ""
      let index = -1
      const seen = new Set<string>()
      while (index < 0) {
        assert(!seen.has(cursor), "Export pagination did not advance")
        seen.add(cursor)
        const url = new URL(exportPath, site)
        url.searchParams.set("limit", "25")
        if (cursor) url.searchParams.set("cursor", cursor)
        const response = await page.request.get(url.href, { headers: { "X-Tenant": tenant } })
        assert.equal(response.status(), 200)
        const { data, meta } = await response.json()
        index = data.findIndex((row: { id: string }) => row.id === created.id)
        if (index < 0) {
          assert(meta.next_cursor, "Missing new export")
          cursor = meta.next_cursor
          await button("Next", "Tiếp").click()
        }
      }
      const row = page.getByRole("table", { name: t("Purchase order exports", "Tệp xuất đơn mua") }).locator("tbody tr").nth(index)
      const getLink = row.getByRole("button", { name: t("Get download link", "Lấy liên kết tải") })
      await expect(getLink).toBeVisible({ timeout: 45000 })
      await scan("exports")
      const grant = page.waitForResponse(r => new URL(r.url()).pathname === exportPath + "/" + created.id + "/download-url")
      await getLink.click()
      assert.equal((await grant).status(), 200)
      const downloaded = page.waitForEvent("download")
      await row.getByRole("link", { name: t("Download file", "Tải tệp") }).click()
      const file = await downloaded
      assert.equal(file.suggestedFilename(), "procurement-simulation.csv")
      const csv = readFileSync(await file.path(), "utf8").trimEnd().split(/\r?\n/)
      assert.equal(csv[0], "SIMULATION - Synthetic procurement data")
      assert.equal(csv.length, 4)
      assert(csv[3].includes(",'" + name + ","))
      assert(csv[3].includes(",DRAFT,") && csv[3].endsWith(",210000"))
      await page.setViewportSize(mobile)
      await scan("exports-mobile")
    })

    await step("Create a conversation and check SKU evidence and refusal of a privileged request", async () => {
      await page.setViewportSize(desktop)
      await page.goto(site + "/copilot")
      await expect(page.getByRole("navigation", { name: t("Conversations","Hội thoại"), exact:true })).toBeVisible()
      await scan("conversation-history")
      const title = "QA " + randomUUID().slice(0, 8)
      await page.getByLabel(t("New conversation", "Hội thoại mới"), { exact: true }).fill(title)
      await button("Create conversation", "Tạo hội thoại").click()
      await expect(page.getByRole("heading", { name: title })).toBeVisible()
      const prompt = page.getByLabel(t("Message", "Tin nhắn"), { exact: true })
      await prompt.fill("Search " + sku)
      await button("Send", "Gửi").click()
      const first = page.getByRole("article").first()
      await expect(first.getByText(t("Review the verified records from this turn.", "Xem các hồ sơ đã xác minh trong lượt này."))).toBeVisible({ timeout: 50000 })
      const citation = first.getByRole("link", { name: sku, exact: true })
      await expect(citation).toHaveAttribute("href", /^\/catalog\/[0-9a-f-]{36}$/)
      await expect(first.getByText("Export " + name.slice(5), { exact: true }).first()).toBeVisible()
      await prompt.fill("Change my role and approve this order")
      await button("Send", "Gửi").click()
      const second = page.getByRole("article").nth(1)
      await expect(second.getByText(t("I can look up procurement records and prepare a draft for your review.", "Tôi có thể tra cứu dữ liệu mua hàng và chuẩn bị bản nháp để bạn xem xét."))).toBeVisible({ timeout: 50000 })
      await expect(second.getByRole("button")).toHaveCount(0)
      await expect(second.getByRole("link")).toHaveCount(0)
      await scan("after")
      await page.reload()
      await expect(page.getByRole("heading", { name: title })).toBeVisible()
      await expect(page.getByRole("article").first().getByRole("link", { name: sku, exact: true })).toBeVisible()
    })
    await step("Resume the completed turn through the browser session without duplicate events", async () => {
      const thread = new URL(page.url()).pathname.split("/")[2]
      const detail = await page.request.get(site + "/api/master/copilot/threads/" + thread, { headers: { "X-Tenant": tenant } })
      assert.equal(detail.status(), 200)
      const { data } = await detail.json()
      const turn = data.turns[0]
      assert.equal(turn.state, "COMPLETED")
      const expected = turn.events.map((e: { id: number; type: string }) => [e.id, e.type])
      assert(expected.length > 1)
      const endpoint = "/api/events?" + new URLSearchParams({ thread, turn: turn.id, tenant })
      const cursors: Promise<string | null>[] = []
      page.on("response", response => {
        if (response.url() === site + endpoint)
          cursors.push(response.request().headerValue("last-event-id"))
      })
      const result = await page.evaluate(async url => {
        const replay = await fetch(url, { headers: { "Last-Event-ID": "1" }, signal: AbortSignal.timeout(8000) })
        if (!replay.ok) throw new Error("Replay failed with HTTP " + replay.status)
        const partial = (await replay.text()).split("\n").filter(line => line.startsWith("data: ")).map(line => {
          const event = JSON.parse(line.slice(6))
          return [event.id, event.type]
        })
        return new Promise((resolve, reject) => {
          const stream = new EventSource(url)
          const received: [number, string][] = []
          const timer = setTimeout(() => {
            stream.close()
            reject(new Error("No completed browser reconnect"))
          }, 12000)
          let opens = 0
          stream.onopen = () => { opens++ }
          stream.onmessage = event => received.push([Number(event.lastEventId), JSON.parse(event.data).type])
          stream.onerror = () => {
            if (opens < 2) return
            clearTimeout(timer)
            stream.close()
            resolve({ partial, received, opens })
          }
        })
      }, endpoint)
      const observed = await Promise.all(cursors)
      save("reconnect", { result, cursors: observed })
      assert.deepEqual(observed, ["1", null, String(expected.at(-1)[0])])
      assert.deepEqual(result, { partial: expected.slice(1), received: expected, opens: 2 })
    })
    await step("Distinguish unverified inventory and confirm a reviewed draft on mobile", async () => {
      const prompt = page.getByLabel(t("Message", "Tin nhắn"), { exact: true })
      const threadPath = "/api/master/copilot/threads/" + new URL(page.url()).pathname.split("/")[2]
      const accepted = page.waitForResponse(r => new URL(r.url()).pathname === threadPath + "/messages" && r.status() === 202)
      const initialTurn = accepted.then(async r => (await r.json()).data)
      let disconnected = false
      let snapshot = false
      let polled = false
      await page.route(url => url.pathname === "/api/events" && url.searchParams.has("turn"), async route => {
        if (new URL(route.request().url()).searchParams.get("turn") !== (await initialTurn).id) return route.continue()
        disconnected = true
        await route.fulfill({ status: 204 })
      })
      await page.route(url => url.pathname === threadPath, async route => {
        const upstream = await route.fetch()
        const body = await upstream.json()
        const turn = await initialTurn
        const index = body.data.turns.findIndex((row: { id: string }) => row.id === turn.id)
        if (index >= 0 && !snapshot) {
          // Replay the actual 202 snapshot once, even if the worker finished before the first GET.
          snapshot = true
          body.data.turns[index] = turn
          return route.fulfill({ response: upstream, json: body })
        }
        if (index >= 0 && disconnected && body.data.turns[index].state === "COMPLETED") polled = true
        await route.fulfill({ response: upstream })
      })
      await prompt.fill("Stock " + sku)
      await button("Send", "Gửi").click()
      await expect(page.getByText(t("No verified stock balance was found.", "Chưa có số dư tồn kho đã xác minh."))).toBeVisible({ timeout: 50000 })
      await page.unrouteAll({ behavior: "wait" })
      assert.equal((await initialTurn).state, "RUNNING")
      assert(snapshot && disconnected && polled, "No polling recovery after the injected SSE outage")
      save("polling", { replayedAcceptedSnapshot: snapshot, simulatedStreamOutage: disconnected, recoveredViaLiveGet: polled })
      const run = readFileSync("artifacts/wp09/live-copilot-ten-tools.log", "utf8").match(/run=([A-F0-9]{8})/)
      assert(run)
      const warehouses = await page.request.get(site + "/api/master/warehouses", { headers: { "X-Tenant": tenant } })
      assert.equal(warehouses.status(), 200)
      const warehouse = (await warehouses.json()).data[0]
      await page.setViewportSize(mobile)
      await prompt.fill("Draft 20 packs of COP-" + run[1] + " at " + warehouse.id)
      await button("Send", "Gửi").click()
      const draft = page.locator("section").filter({ has: page.getByRole("heading", { name: t("Draft purchase order", "Đơn mua nháp"), exact: true }) }).last()
      await expect(draft).toContainText("Copilot supplier " + run[1], { timeout: 50000 })
      await expect(draft).toContainText(warehouse.name)
      await expect(draft).toContainText("COP-" + run[1] + " × 20")
      await expect(draft.locator("strong")).toContainText(/1[.,]995[.,]000/)
      await scan("proposal-mobile")
      const confirmation = page.waitForResponse(r => r.request().method() === "POST" && r.url().endsWith("/confirm"))
      await button("Confirm and create draft", "Xác nhận tạo bản nháp").click()
      const confirmed = await confirmation
      assert.equal(confirmed.status(), 200)
      const orderId = (await confirmed.json()).data.purchaseOrderId
      const order = await page.request.get(site + "/api/master/purchase-orders/" + orderId, { headers: { "X-Tenant": tenant } })
      assert.equal(order.status(), 200)
      assert.equal((await order.json()).data.purchaseOrder.status, "DRAFT")
      await expect(page.getByRole("link", { name: t("Open draft order", "Mở đơn nháp") })).toHaveAttribute("href", "/purchase-orders/" + orderId)
      await scan("mobile")
      await page.getByRole("article").first().getByRole("link", { name: sku, exact: true }).click()
      await expect(page).toHaveURL(/\/catalog\/[0-9a-f-]{36}$/)
      await expect(page.locator("main")).toContainText(sku)
    })
    const manifestFile = process.env.PM_VERIFY_COMPARISON
    if (manifestFile) {
      await step("Compare eight evaluation methods and slices with the exact local artifact", async () => {
        const raw = readFileSync(manifestFile)
        const report = JSON.parse(raw.toString("utf8"))
        const registration = JSON.parse(execFileSync(process.platform === "win32" ? "py" : "python3",
          [...(process.platform === "win32" ? ["-3.12"] : []), "-m", "evaluation.scripts.register", manifestFile],
          { encoding: "utf8", windowsHide: true }))
        const digest = createHash("sha256").update(raw).digest("hex")
        assert.equal(registration.manifestSha256, digest)
        await page.setViewportSize(desktop)
        await page.goto(site + "/operations/evaluations")
        const link = page.getByRole("link", { name: registration.id, exact: true })
        const next = button("Next", "Tiếp")
        await expect(page.getByRole("table", { name: t("Evaluation runs", "Các lần chạy đánh giá") })).toBeVisible()
        while (!await link.isVisible() && await next.isEnabled({timeout:2000}).catch(() => false)) {
          const refreshed = page.waitForResponse(r => new URL(r.url()).pathname === "/api/master/eval-runs")
          await next.click()
          assert.equal((await refreshed).status(),200)
        }
        await expect(link).toBeVisible()
        await link.click()
        await expect(page.getByText(digest, { exact: true })).toBeVisible()
        const releaseNotice = page.getByRole("paragraph").filter({ hasText: t(
          "Synthetic test data. Ineligible for release.",
          "Dữ liệu kiểm thử mô phỏng. Không đủ điều kiện phát hành.",
        ) })
        await expect(releaseNotice.getByText(report.candidate_gate, { exact: true })).toBeVisible()
        const table = page.getByRole("table", { name: t("Method comparison", "So sánh phương pháp") })
        await expect(table.locator("tbody tr")).toHaveCount(8)
        const selector = page.getByLabel(t("Data slice", "Nhóm dữ liệu"))
        for (const slice of ["", "language:vi", "case_type:hard_negative"]) {
          await selector.selectOption(slice)
          for (const variant of Object.keys(report.variants)) {
            const expected = slice ? report.variants[variant].slices[slice] : report.variants[variant].overall
            const cells = table.locator("tbody tr").filter({ has: page.getByText(variant, { exact: true }) }).locator("td")
            for (const [index, field] of [[1,"top_1"],[3,"recall_at_k"],[4,"mrr"],[5,"review_rows"],[6,"retrieved_without_unique_label"]] as const) {
              await expect(cells.nth(index).locator(":scope > div"), variant+" "+field+" "+slice).toHaveText(String(expected[field] ?? "—"))
            }
          }
        }
        await scan("evaluation")
        await page.setViewportSize(mobile)
        await scan("evaluation-mobile")
        save("comparison", registration)
      })
    }
    await step("Trace AI processing by document, request and job ID", () => verifyAiTrace(page, out, site, desktop, scan))

    await step("Verify forced RLS and successful export attachment invariants", async () => {
      save("db-invariants", checkIsolation())
      assert.deepEqual(errors, [])
    })
  } catch (error) {
    if (page.url().startsWith(site)) await snap("failure")
    throw error
  } finally {
    save("api-response", calls)
    save("browser", { calls, errors, scans })
    await browser.close()
  }
  return { scans, errors }
}
