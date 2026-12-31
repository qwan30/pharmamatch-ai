import { chromium, expect, type Page, type Response } from "@playwright/test"
import { AxeBuilder } from "@axe-core/playwright"
import { execFileSync } from "node:child_process"
import { createHash, randomUUID } from "node:crypto"
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs"
import { join } from "node:path"
import { parseEnv } from "node:util"
import assert from "node:assert/strict"
import { VisualError, type Step } from "./journey.ts"

const SITE = "http://127.0.0.1:3180"
const TENANT_A = "11111111-1111-4111-8111-111111111111"

function makeCleanPdf(tag: string): Buffer {
  const safe = tag.replace(/[^A-Za-z0-9 _.-]/g, "")
  const stream = Buffer.from(
    `BT /F1 11 Tf 40 740 Td (Supplier: PharmaMatch Synthetic | Quote No: QT-${safe}) Tj ` +
      `0 -24 Td (SUP-A-0101 | PANA EXAMPLE EXTRA 500/65 H100 | 20 | 95.000 VND) Tj ` +
      `0 -20 Td (SUP-A-0102 | AMOX EXAMPLE 500 H100 | 30 | 120.000 VND) Tj ET`,
    "ascii",
  )
  const objects = [
    Buffer.from("1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n", "ascii"),
    Buffer.from("2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n", "ascii"),
    Buffer.from(
      "3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n",
      "ascii",
    ),
    Buffer.from("4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n", "ascii"),
    Buffer.concat([
      Buffer.from(`5 0 obj\n<< /Length ${stream.length} >>\nstream\n`, "ascii"),
      stream,
      Buffer.from("\nendstream\nendobj\n", "ascii"),
    ]),
  ]
  const header = Buffer.from("%PDF-1.4\n%\xe2\xe3\xcf\xd3\n", "latin1")
  const parts: Buffer[] = [header]
  const offsets: number[] = []
  let pos = header.length
  for (const obj of objects) {
    offsets.push(pos)
    parts.push(obj)
    pos += obj.length
  }
  const xrefPos = pos
  const xrefLines = [`xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`]
  for (const off of offsets) xrefLines.push(`${String(off).padStart(10, "0")} 00000 n \n`)
  xrefLines.push(
    `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefPos}\n%%EOF\n`,
  )
  parts.push(Buffer.from(xrefLines.join(""), "ascii"))
  return Buffer.concat(parts)
}

function makeJsPdf(tag: string): Buffer {
  const clean = makeCleanPdf(tag).toString("latin1")
  const poisoned = clean.replace(
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Catalog /Pages 2 0 R /OpenAction << /S /JavaScript /JS (app.alert(1)) >> >>",
  )
  return Buffer.from(poisoned, "latin1")
}

function queryDbInvariants(cleanDocId: string, maliciousDocId: string): Record<string, unknown> {
  const sql = `
    SELECT json_build_object(
      'checked_at', clock_timestamp(),
      'restricted_tables', (SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relrowsecurity AND relforcerowsecurity),
      'wp03_rls_tables', (
        SELECT json_agg(json_build_object('table', relname, 'rls', relrowsecurity, 'force', relforcerowsecurity) ORDER BY relname)
        FROM pg_class
        WHERE relnamespace='public'::regnamespace
          AND relname IN ('documents','document_pages','file_scan_results','jobs','job_attempts','outbox_events')
      ),
      'wp04_rls_tables', (
        SELECT json_agg(json_build_object('table', relname, 'rls', relrowsecurity, 'force', relforcerowsecurity) ORDER BY relname)
        FROM pg_class
        WHERE relnamespace='public'::regnamespace
          AND relname IN ('document_runs','document_artifacts','document_headers','extracted_rows','row_revisions','ai_usage_events','ai_daily_budgets')
      ),
      'wp05_rls_tables', (
        SELECT json_agg(json_build_object('table', relname, 'rls', relrowsecurity, 'force', relforcerowsecurity) ORDER BY relname)
        FROM pg_class
        WHERE relnamespace='public'::regnamespace
          AND relname IN ('catalog_index_generations','match_runs','match_candidates','match_decisions')
      ),
      'bypass_roles', (
        SELECT json_agg(json_build_object('role', rolname, 'bypassrls', rolbypassrls) ORDER BY rolname)
        FROM pg_roles WHERE rolname IN ('pharmamatch_app','pharmamatch_login')
      ),
      'clean_document', (
        SELECT row_to_json(d) FROM (
          SELECT id, status, sha256, detected_mime, version FROM documents WHERE id = '${cleanDocId}'
        ) d
      ),
      'clean_scans', COALESCE((
        SELECT json_agg(row_to_json(s) ORDER BY s.created_at) FROM (
          SELECT verdict, detected_mime, server_sha256, reason_codes, created_at FROM file_scan_results WHERE document_id = '${cleanDocId}'
        ) s
      ), '[]'::json),
      'clean_runs_count', (SELECT count(*) FROM document_runs WHERE document_id = '${cleanDocId}'),
      'clean_extracted_rows_count', (SELECT count(*) FROM extracted_rows WHERE document_id = '${cleanDocId}'),
      'clean_row_revisions_count', (
        SELECT count(*) FROM row_revisions WHERE row_id IN (SELECT id FROM extracted_rows WHERE document_id = '${cleanDocId}')
      ),
      'clean_match_runs_count', (SELECT count(*) FROM match_runs WHERE document_id = '${cleanDocId}'),
      'clean_match_decisions_count', (
        SELECT count(*) FROM match_decisions WHERE match_run_id IN (SELECT id FROM match_runs WHERE document_id = '${cleanDocId}')
      ),
      'malicious_document', (
        SELECT row_to_json(d) FROM (
          SELECT id, status, rejection_reason, version FROM documents WHERE id = '${maliciousDocId}'
        ) d
      ),
      'malicious_scans', COALESCE((
        SELECT json_agg(row_to_json(s) ORDER BY s.created_at) FROM (
          SELECT verdict, detected_mime, reason_codes, created_at FROM file_scan_results WHERE document_id = '${maliciousDocId}'
        ) s
      ), '[]'::json),
      'malicious_non_scan_jobs', (
        SELECT count(*) FROM jobs WHERE entity_id = '${maliciousDocId}' AND stage <> 'DOCUMENT_SCAN'
      ),
      'job_attempts', COALESCE((
        SELECT json_agg(row_to_json(a) ORDER BY a.started_at) FROM (
          SELECT job_id, attempt_no, fence_token, outcome, started_at FROM job_attempts
          WHERE job_id IN (SELECT id FROM jobs WHERE entity_id IN ('${cleanDocId}', '${maliciousDocId}'))
        ) a
      ), '[]'::json)
    );
  `
  const raw = execFileSync(
    "docker",
    [
      "compose",
      "-p",
      process.env.PM_COMPOSE_PROJECT ?? "pmwp01",
      "--env-file",
      ".env.wp01",
      "exec",
      "-T",
      "postgres",
      "psql",
      "-U",
      "postgres",
      "-d",
      "pharmamatch",
      "-v",
      "ON_ERROR_STOP=1",
      "-Atc",
      sql,
    ],
    { encoding: "utf8", windowsHide: true },
  )
  return JSON.parse(raw.trim()) as Record<string, unknown>
}

export async function documentsJourney(
  out: string,
  locale: string,
  headed: boolean,
  steps: Step[],
) {
  const { PM_USER_PASSWORD: password } = parseEnv(readFileSync(".env.wp01", "utf8"))
  assert(password, "Missing PM_USER_PASSWORD in .env.wp01")

  const browser = await chromium.launch({ headless: !headed, slowMo: 120 })
  const context = await browser.newContext({
    viewport: { width: 1440, height: 930 },
    reducedMotion: "reduce",
  })
  const page = await context.newPage()
  page.setDefaultTimeout(20000)

  const t = (en: string, vi: string) => (locale === "vi" ? vi : en)
  const button = (en: string, vi: string) => page.getByRole("button", { name: t(en, vi), exact: true })

  const errors: string[] = []
  const scans: { label: string; violations: string[] }[] = []
  const calls: { path: string; method: string; status: number; requestId?: string; cacheControl?: string }[] = []

  const suffix = randomUUID().slice(0, 8)
  const cleanName = `synthetic-quote-${suffix}.pdf`
  const cleanPdf = makeCleanPdf(`clean-${suffix}`)
  const cleanSha = createHash("sha256").update(cleanPdf).digest("hex")
  const badName = `malicious-js-${suffix}.pdf`
  const badPdf = makeJsPdf(`bad-${suffix}`)

  let cleanDocId = ""
  let maliciousDocId = ""

  const snap = async (name: string) => {
    await page.evaluate(() => window.scrollTo(0, 0))
    const target = join(out, name + ".png")
    await page.screenshot({ path: target, animations: "disabled", fullPage: true })
    return target
  }

  const scan = async (label: string) => {
    await page.evaluate(() => document.fonts.ready)
    const result = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze()
    const violations = result.violations.map(
      (v) => v.id + " " + v.nodes.map((n) => n.target).join(",") + " " + v.nodes[0].failureSummary,
    )
    if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1)) {
      violations.push("page overflow")
    }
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

  const uploadViaUi = async (
    p: Page,
    fileName: string,
    mimeType: string,
    buffer: Buffer,
  ): Promise<{ documentId: string; jobId: string }> => {
    await p.goto(SITE + "/documents")
    await button("Upload documents", "Tải lên chứng từ").click()
    const dialog = p.getByRole("dialog")
    await dialog.waitFor()

    const initWait = p.waitForResponse(
      (r: Response) =>
        r.url().startsWith(SITE + "/api/master/documents/upload-url") &&
        r.request().method() === "POST",
    )
    const putWait = p.waitForResponse(
      (r: Response) =>
        r.url().startsWith(SITE + "/api/storage/upload/") &&
        r.request().method() === "PUT",
    )
    const finWait = p.waitForResponse(
      (r: Response) =>
        r.url().startsWith(SITE + "/api/master/documents/") &&
        /\/documents\/[0-9a-f-]{36}\/finalize$/.test(new URL(r.url()).pathname) &&
        r.request().method() === "POST",
    )

    await dialog.locator('input[type="file"]').setInputFiles({
      name: fileName,
      mimeType,
      buffer,
    })

    const submitBtn = dialog.locator('button[type="submit"]')
    await expect(submitBtn).toBeEnabled()
    await submitBtn.click()

    const initRes = await initWait
    assert.equal(initRes.status(), 201, `upload-url expected 201, got ${initRes.status()}`)
    const putRes = await putWait
    assert.equal(putRes.status(), 200, `storage upload expected 200, got ${putRes.status()}`)
    const finRes = await finWait
    assert.equal(finRes.status(), 202, `finalize expected 202, got ${finRes.status()}`)
    const finJson = (await finRes.json()) as {
      data: { document: { id: string }; job: { id: string } }
    }
    return { documentId: finJson.data.document.id, jobId: finJson.data.job.id }
  }

  page.on("response", (r) => {
    if (!r.url().startsWith(SITE + "/api/")) return
    const rawPath = new URL(r.url()).pathname
    const path = rawPath.replace(/^(\/api\/storage\/(?:upload|download)\/)[^/]+$/, "$1[redacted]")
    const cc = r.headers()["cache-control"]
    calls.push({
      path,
      method: r.request().method(),
      status: r.status(),
      requestId: r.headers()["x-request-id"],
      cacheControl: cc,
    })
    if (path.startsWith("/api/master/") || path.startsWith("/api/storage/")) {
      if (!cc?.includes("no-store")) errors.push("Cacheable " + path)
    }
    if (r.status() >= 500) errors.push(`${path} ${r.status()}`)
  })
  page.on("pageerror", (e) => errors.push(e.message.slice(0, 180)))
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text().split("?")[0].slice(0, 180))
  })

  try {
    await step("OIDC sign-in and /documents inbox baseline", async () => {
      await page.addInitScript((lang) => {
        if (location.origin === "http://127.0.0.1:3180") localStorage.setItem("pm-language", lang)
      }, locale)
      await page.goto(SITE + "/login")
      await button("Sign in with SSO", "Đăng nhập SSO").click()
      await page.locator("#username").fill("admin")
      await page.locator("#password").fill(password)
      await page.locator("#kc-login").click()
      await button("Hanoi Pharmacy", "Hanoi Pharmacy").click()
      await page.waitForURL(SITE + "/settings")
      await page.goto(SITE + "/documents")
      await page.locator("main").waitFor()
      await expect(page.locator("main")).toHaveAttribute("data-query-scope", TENANT_A)
      await snap("before")
      await scan("documents inbox")
    })

    await step("Upload clean synthetic quote PDF -> scan -> extract -> inspect rows & preview", async () => {
      const uploaded = await uploadViaUi(page, cleanName, "application/pdf", cleanPdf)
      cleanDocId = uploaded.documentId

      await page.goto(`${SITE}/documents/${cleanDocId}`)
      await expect
        .poll(
          async () => {
            const res = await page.request.get(`${SITE}/api/master/documents/${cleanDocId}`, {
              headers: { "X-Tenant": TENANT_A },
            })
            if (!res.ok()) return ""
            const body = (await res.json()) as { data: { document: { status: string } } }
            return body.data.document.status
          },
          { timeout: 60000, intervals: [500, 1000] },
        )
        .toMatch(/^(NEEDS_REVIEW|QUEUED_FOR_MATCH|READY)$/)

      const extRes = await page.request.get(`${SITE}/api/master/documents/${cleanDocId}/extracted`, {
        headers: { "X-Tenant": TENANT_A },
      })
      assert.equal(extRes.status(), 200, `GET /extracted failed: ${extRes.status()}`)
      const extBody = (await extRes.json()) as {
        data: {
          pages: unknown[]
          extractedRows: unknown[]
          evidenceAnchors: unknown[]
        }
      }
      assert(extBody.data.pages.length >= 1, "Expected >= 1 extracted page")
      assert(extBody.data.extractedRows.length >= 1, "Expected >= 1 extracted row")
      assert(extBody.data.evidenceAnchors.length >= 1, "Expected >= 1 evidence anchor")

      // Wait for WP05 hybrid matching to complete on the extracted quote PDF
      await expect
        .poll(
          async () => {
            const mRes = await page.request.get(`${SITE}/api/master/documents/${cleanDocId}/matches`, {
              headers: { "X-Tenant": TENANT_A },
            })
            if (!mRes.ok()) return 0
            const mBody = (await mRes.json()) as { data: { rows: unknown[] } }
            return mBody.data.rows.length
          },
          { timeout: 60000, intervals: [500, 1000] },
        )
        .toBeGreaterThanOrEqual(1)

      await page.reload()
      await expect(page.locator("main")).toContainText(cleanName)
      await expect(page.locator("main")).toContainText(cleanSha.slice(0, 12))
      await expect(page.locator("main")).toContainText(/PANA EXAMPLE|SUP-A-0101/i)
      const detailPng = await snap("doc-detail-after")
      mkdirSync("artifacts/wp04", { recursive: true })
      copyFileSync(detailPng, "artifacts/wp04/doc-extraction-ui.png")
      mkdirSync("artifacts/wp05", { recursive: true })
      copyFileSync(detailPng, "artifacts/wp05/doc-matches-ui.png")
      await scan("document detail extracted and matched")
    })

    await step("AT-06 upload malicious active-JS PDF -> QUARANTINED -> REJECTED UX", async () => {
      const uploaded = await uploadViaUi(page, badName, "application/pdf", badPdf)
      maliciousDocId = uploaded.documentId

      await page.goto(`${SITE}/documents/${maliciousDocId}`)
      await expect
        .poll(
          async () => {
            const res = await page.request.get(`${SITE}/api/master/documents/${maliciousDocId}`, {
              headers: { "X-Tenant": TENANT_A },
            })
            if (!res.ok()) return ""
            const body = (await res.json()) as { data: { document: { status: string } } }
            return body.data.document.status
          },
          { timeout: 45000, intervals: [500, 1000] },
        )
        .toBe("REJECTED")

      await page.reload()
      await expect(page.locator("main")).toContainText(badName)
      await snap("quarantine-reject")
      await scan("document quarantine reject")
    })

    await step("Inspect /operations/jobs durable job ledger, attempts, and mobile layout", async () => {
      await page.goto(SITE + "/operations/jobs")
      await page.locator("main table, main [role='table']").first().waitFor()
      await expect(page.locator("main")).toContainText(/DOCUMENT_SCAN|SUCCEEDED|Quét/i)
      const jobsPng = await snap("after")
      mkdirSync("artifacts/wp03", { recursive: true })
      copyFileSync(jobsPng, "artifacts/wp03/jobs-ui-after.png")
      await scan("operations jobs")

      await page.setViewportSize({ width: 390, height: 844 })
      await page.locator("main").waitFor()
      await scan("operations jobs mobile")
      await snap("mobile")
    })

    await step("Verify PostgreSQL WP03–WP05 FORCE RLS, extraction, and matching DB invariants", async () => {
      const invariants = queryDbInvariants(cleanDocId, maliciousDocId)
      assert(Number(invariants.restricted_tables) >= 41, `Expected >=41 RLS tables: ${invariants.restricted_tables}`)
      const wp03Tables = invariants.wp03_rls_tables as { table: string; rls: boolean; force: boolean }[]
      assert.equal(wp03Tables.length, 6)
      assert(wp03Tables.every((row) => row.rls && row.force))
      const wp04Tables = invariants.wp04_rls_tables as { table: string; rls: boolean; force: boolean }[]
      assert.equal(wp04Tables.length, 7)
      assert(wp04Tables.every((row) => row.rls && row.force))
      const wp05Tables = invariants.wp05_rls_tables as { table: string; rls: boolean; force: boolean }[]
      assert.equal(wp05Tables.length, 4)
      assert(wp05Tables.every((row) => row.rls && row.force))
      const bypass = invariants.bypass_roles as { role: string; bypassrls: boolean }[]
      assert(bypass.every((row) => !row.bypassrls))
      const cleanDoc = invariants.clean_document as { status: string; sha256: string }
      assert(["NEEDS_REVIEW", "QUEUED_FOR_MATCH", "READY"].includes(cleanDoc.status), cleanDoc.status)
      assert.equal(cleanDoc.sha256, cleanSha)
      assert(Number(invariants.clean_runs_count) >= 1, "Expected >=1 document_runs row")
      assert(Number(invariants.clean_extracted_rows_count) >= 1, "Expected >=1 extracted_rows row")
      assert(Number(invariants.clean_row_revisions_count) >= 1, "Expected >=1 row_revisions row")
      assert(Number(invariants.clean_match_runs_count) >= 1, "Expected >=1 match_runs row")
      assert(Number(invariants.clean_match_decisions_count) >= 1, "Expected >=1 match_decisions row")
      const badDoc = invariants.malicious_document as { status: string }
      assert.equal(badDoc.status, "REJECTED")
      assert.equal(Number(invariants.malicious_non_scan_jobs), 0)
      writeFileSync(join(out, "db-invariants.json"), JSON.stringify(invariants, null, 2) + "\n")
    })

    assert.deepEqual(errors, [])
  } catch (err) {
    if (page.url().startsWith(SITE)) await snap("failure")
    throw err
  } finally {
    writeFileSync(join(out, "api-response.json"), JSON.stringify(calls, null, 2) + "\n")
    writeFileSync(join(out, "browser.json"), JSON.stringify({ calls, errors, scans }, null, 2) + "\n")
    await browser.close()
  }
  return { scans, errors }
}
