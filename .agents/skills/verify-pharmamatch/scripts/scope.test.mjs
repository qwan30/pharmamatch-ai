import test from "node:test"
import assert from "node:assert/strict"
import { resolveScopes } from "./scope.mjs"

const f1 = "auth-and-tenant-isolation"
const f2 = "catalog-and-indexing"
const f3 = "document-ingestion-ocr"
const manifest = {
  enabled_features: [f1, f2, f3],
  scopes: {
    [f1]: "wp01-foundation",
    [f2]: "wp05-index",
    [f3]: "full",
  },
  full_ready: false,
}

test("named partial and enabled scopes agree through WP05", () => {
  assert.deepEqual(resolveScopes(manifest, "--enabled"), [
    [f1, "wp01-foundation"],
    [f2, "wp05-index"],
    [f3, "full"],
  ])
  assert.deepEqual(resolveScopes(manifest, f2), [[f2, "wp05-index"]])
  assert.deepEqual(resolveScopes(manifest, f3), [[f3, "full"]])
  assert.deepEqual(resolveScopes(manifest, f3, "full"), [[f3, "full"]])
  assert.throws(() => resolveScopes(manifest, f2, "full"))
  assert.throws(() => resolveScopes(manifest, f1, "full"))
  assert.throws(() => resolveScopes(manifest, "all"))
  assert.throws(() => resolveScopes(manifest, "entity-resolution-review"))
  assert.throws(() => resolveScopes({ ...manifest, full_ready: true }, "all"))
})
