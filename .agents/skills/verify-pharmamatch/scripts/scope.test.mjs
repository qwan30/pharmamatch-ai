import test from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { resolveScopes } from "./scope.mjs"

const f1 = "auth-and-tenant-isolation"
const f2 = "catalog-and-indexing"
const f3 = "document-ingestion-ocr"
const f4 = "entity-resolution-review"
const f5 = "procurement-sourcing-approvals"
const f6 = "receiving-lots-inventory"
const f7 = "three-way-invoice-reconcile"
const f8 = "procurement-copilot-and-ai-ops"
const manifest = JSON.parse(readFileSync(new URL("../manifest.json", import.meta.url), "utf8"))

test("strict release cannot select just one feature", () => {
  const full = { ...manifest, full_ready: true, scopes: Object.fromEntries(manifest.enabled_features.map(key => [key, "full"])) }
  assert.throws(() => resolveScopes(full, f1, undefined, true), /all/)
  assert.throws(() => resolveScopes(manifest, "--enabled", undefined, true))
  assert.equal(resolveScopes(full, "--enabled", undefined, true).length, 8)
})

test("named partial and enabled scopes agree through WP10", () => {
  assert.deepEqual(resolveScopes(manifest, "--enabled"), [
    [f1, "wp01-foundation"],
    [f2, "wp05-index"],
    [f3, "full"],
    [f4, "wp06-review"],
    [f5, "wp07-procurement"],
    [f6, "wp08-receiving"],
    [f7, "wp08-invoicing"],
    [f8, "wp10-copilot-reports"],
  ])
  assert.deepEqual(resolveScopes(manifest, f2), [[f2, "wp05-index"]])
  assert.deepEqual(resolveScopes(manifest, f3), [[f3, "full"]])
  assert.deepEqual(resolveScopes(manifest, f3, "full"), [[f3, "full"]])
  assert.deepEqual(resolveScopes(manifest, f4), [[f4, "wp06-review"]])
  assert.deepEqual(resolveScopes(manifest, f5), [[f5, "wp07-procurement"]])
  assert.deepEqual(resolveScopes(manifest, f6), [[f6, "wp08-receiving"]])
  assert.deepEqual(resolveScopes(manifest, f7), [[f7, "wp08-invoicing"]])
  assert.throws(() => resolveScopes(manifest, f7, "full"))
  assert.throws(() => resolveScopes(manifest, f6, "full"))
  assert.throws(() => resolveScopes(manifest, f5, "full"))
  assert.throws(() => resolveScopes(manifest, f4, "full"))
  assert.throws(() => resolveScopes(manifest, f2, "full"))
  assert.throws(() => resolveScopes(manifest, f1, "full"))
  assert.throws(() => resolveScopes(manifest, "all"))
  assert.deepEqual(resolveScopes(manifest, f8), [[f8, "wp10-copilot-reports"]])
  assert.throws(() => resolveScopes(manifest, f8, "full"))
  assert.throws(() => resolveScopes(manifest, "unknown-feature"))
  assert.equal(manifest.full_ready, false)
  assert.throws(() => resolveScopes({ ...manifest, full_ready: true }, "all"))
})
