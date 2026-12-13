import { readFileSync, mkdirSync, writeFileSync, existsSync } from "node:fs"
import { execFileSync } from "node:child_process"
import { join, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { parseArgs } from "node:util"
import assert from "node:assert/strict"
import { resolveScopes } from "./scope.mjs"
import { journey, VisualError, type Step } from "./journey.ts"

import { catalogJourney } from "./catalog.ts"

const skill = fileURLToPath(new URL("../", import.meta.url))
const root = resolve(skill, "../../..")
process.chdir(root)
const read = (path: string) => readFileSync(path, "utf8")
const json = (path: string) => JSON.parse(read(path))
const manifest = json(join(skill, "manifest.json"))
const stamp = () => execFileSync("git", ["rev-parse", "HEAD"], { encoding: "utf8", windowsHide: true }).trim()
const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    enabled: { type: "boolean" },
    scope: { type: "string" },
    locale: { type: "string", default: "vi" },
    headed: { type: "boolean" },
    "keep-artifacts": { type: "boolean", default: true },
    "fail-fast": { type: "boolean" },
    "strict-release": { type: "boolean" },
  },
})
const target = values.enabled ? "--enabled" : positionals[0]
assert.equal(positionals.length, values.enabled ? 0 : 1)
assert(values.locale === "vi" || values.locale === "en")
const pending = read(join(root, "docs/release-checklist.md"))
  .split("\n")
  .filter((line) => line.startsWith("| AT-") && line.includes("| pending_wp |"))
  .map((line) => {
    const [, id, scope, status, owner, first_runnable] = line.split("|").map((x) => x.trim())
    return { id, scope, status, owner, first_runnable }
  })
assert(pending.length >= 8, "Missing pending WP01 scenarios")
if (values["strict-release"] || target === "all") throw new Error("Release blocked by pending scenarios")
const scopes = resolveScopes(manifest, target, values.scope)
for (const [name, scope] of scopes) {
  const catalog = name === "catalog-and-indexing" && scope === "wp02-catalog"
  if (!catalog && (name !== "auth-and-tenant-isolation" || scope !== "wp01-foundation"))
    throw new Error("No implemented checks for requested scope")
  const out = join(root, "artifacts/verify", name)
  mkdirSync(out, { recursive: true })
  const steps: Step[] = []
  const results: Record<string, unknown> = {
    revision: stamp(),
    scope,
    name,
    locale: values.locale,
    steps,
    pending,
    started: new Date().toISOString(),
    status: "failed",
  }
  const save = (file: string, data: unknown) =>
    writeFileSync(join(out, file), JSON.stringify(data, null, 2) + "\n")
  const start = Date.now()
  let phase = "health"
  try {
    for (const url of [
      "http://127.0.0.1:8181/health/ready",
      "http://127.0.0.1:8182/health/ready",
      "http://127.0.0.1:3180/login",
      "http://127.0.0.1:8180/realms/pharmamatch/.well-known/openid-configuration",
    ]) {
      const r = await fetch(url, { signal: AbortSignal.timeout(10000) })
      assert(r.ok, "Local service unavailable: " + url)
      await r.body?.cancel()
    }
    steps.push({ name: "health", status: "passed", ms: Date.now() - start })
    phase = "api"
    const now = Date.now()
    const win = process.platform === "win32"
    execFileSync(
      win ? "py" : "python3",
      [...(win ? ["-3.12"] : []), "scripts/wp01/stack.py", catalog ? "test-catalog" : "test-foundation"],
      { windowsHide: true, stdio: "inherit" },
    )
    const evidence = join(root, catalog ? "artifacts/wp02" : "artifacts/wp01")
    if (catalog) {
      for (const fn of ["api-response.json", "db-invariants.json"]) save(fn, json(join(evidence, fn)))
      for (const fn of [
        "at02-sku-revision-collision.log",
        "at03-bulk-import-resume.log",
        "catalog-export-formula-check.log",
      ])
        assert(read(join(evidence, fn)).length > 50)
    } else {
      for (const fn of [
        "rls-pgx-pool-reuse-01010.log",
        "revocation-wp01-test.log",
        "idempotency-conflict-test.log",
      ]) {
        assert(existsSync(join(evidence, fn)) && read(join(evidence, fn)).length > 50)
      }
      save(
        "api-response.json",
        ["isolation", "concurrency"].flatMap((f) => json(join(evidence, f + ".json"))),
      )
    }
    steps.push({
      name: catalog
        ? "AT-02, AT-03, AT-16 and AT-35 catalog API and SQL assertions"
        : "AT-01, AT-36, AT-39, INV-04, INV-10 API and SQL assertions",
      status: "passed",
      ms: Date.now() - now,
    })
    phase = "browser"
    const observed = await (catalog ? catalogJourney : journey)(out, values.locale, !!values.headed, steps)
    Object.assign(results, { axe: observed.scans, consoleErrors: observed.errors, status: "passed" })
    console.log(scope + " passed.", pending.length, "deferred assertions.")
  } catch (e) {
    results.phase = phase
    results.error = (e instanceof Error ? e.message : "Unknown failure").split("\n")[0].slice(0, 180)
    console.error("Failed phase", phase, results.error)
    process.exitCode = e instanceof VisualError ? 3 : phase === "health" ? 2 : 1
  } finally {
    results.durationMs = Date.now() - start
    save("test-results.json", results)
  }
}
