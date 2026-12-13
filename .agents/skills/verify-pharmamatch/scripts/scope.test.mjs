import test from "node:test"
import assert from "node:assert/strict"
import { resolveScopes } from "./scope.mjs"

const f1 = "auth-and-tenant-isolation"
const f2 = "catalog-and-indexing"
const f3 = "document-ingestion-ocr"
const f4 = "entity-resolution-review"
const f5 = "procurement-sourcing-approvals"
const f6 = "receiving-lots-inventory"
const f7 = "three-way-invoice-reconcile"
const manifest = {
  enabled_features: [f1, f2, f3, f4, f5, f6, f7],
  scopes: {
    [f1]: "wp01-foundation",
    [f2]: "wp05-index",
    [f3]: "full",
    [f4]: "wp06-review",
    [f5]: "wp07-procurement",
    [f6]: "wp08-receiving",
    [f7]: "wp08-invoicing",
  },
  full_ready: false,
}

test("named partial and enabled scopes agree through WP08", () => {
  assert.deepEqual(resolveScopes(manifest, "--enabled"), [
    [f1, "wp01-foundation"],
    [f2, "wp05-index"],
    [f3, "full"],
    [f4, "wp06-review"],
    [f5, "wp07-procurement"],
    [f6, "wp08-receiving"],
    [f7, "wp08-invoicing"],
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
  assert.throws(() => resolveScopes(manifest, "procurement-copilot-and-ai-ops"))
  assert.throws(() => resolveScopes({ ...manifest, full_ready: true }, "all"))
})
