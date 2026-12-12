import test from "node:test"
import assert from "node:assert/strict"
import { resolveScopes } from "./scope.mjs"

const feature="auth-and-tenant-isolation"
const manifest={enabled_features:[feature],scopes:{[feature]:"wp01-foundation"},full_ready:false}
test("named partial and enabled scopes agree",()=>{
  const expected=[[feature,"wp01-foundation"]]
  for(const name of [feature,"--enabled"]) assert.deepEqual(resolveScopes(manifest,name),expected)
  assert.throws(()=>resolveScopes(manifest,feature,"full"))
  assert.throws(()=>resolveScopes(manifest,"all"))
  assert.throws(()=>resolveScopes(manifest,"catalog-and-indexing"))
  assert.throws(()=>resolveScopes({...manifest,full_ready:true},"all"))
})
