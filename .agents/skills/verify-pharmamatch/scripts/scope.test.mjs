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
const partialManifest = {
  ...manifest,
  full_ready: false,
  scopes: {
    [f1]: "wp01-foundation",
    [f2]: "wp05-index",
    [f3]: "full",
    [f4]: "wp06-review",
    [f5]: "wp07-procurement",
    [f6]: "wp08-receiving",
    [f7]: "wp08-invoicing",
    [f8]: "wp10-copilot-reports",
  },
}

test("strict release cannot select just one feature", () => {
  assert.throws(() => resolveScopes(manifest, f1, undefined, true), /all/)
  assert.equal(resolveScopes(manifest, "--enabled", undefined, true).length, 8)
})

test("full and partial manifests resolve their declared scopes", () => {
  assert.deepEqual(resolveScopes(manifest, "--enabled"), manifest.enabled_features.map(key => [key, "full"]))
  assert.deepEqual(resolveScopes(manifest, f1), [[f1, "full"]])
  assert.deepEqual(resolveScopes(manifest, f8, "full"), [[f8, "full"]])
  assert.deepEqual(resolveScopes(manifest, "all", undefined, true), manifest.enabled_features.map(key => [key, "full"]))

  assert.deepEqual(resolveScopes(partialManifest, "--enabled"), [
    [f1, "wp01-foundation"],
    [f2, "wp05-index"],
    [f3, "full"],
    [f4, "wp06-review"],
    [f5, "wp07-procurement"],
    [f6, "wp08-receiving"],
    [f7, "wp08-invoicing"],
    [f8, "wp10-copilot-reports"],
  ])
  assert.deepEqual(resolveScopes(partialManifest, f2), [[f2, "wp05-index"]])
  assert.deepEqual(resolveScopes(partialManifest, f3, "full"), [[f3, "full"]])
  assert.throws(() => resolveScopes(partialManifest, f1, "full"))
  assert.throws(() => resolveScopes(partialManifest, "all"))
  assert.throws(() => resolveScopes(partialManifest, "all", undefined, true))
  assert.throws(() => resolveScopes(manifest, "unknown-feature"))
})
