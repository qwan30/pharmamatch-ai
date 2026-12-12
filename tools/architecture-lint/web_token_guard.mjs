import { readFileSync, readdirSync, existsSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { join } from "node:path"
import { createRequire } from "node:module"
const ts = createRequire(new URL("../../apps/web/package.json", import.meta.url))("typescript")

function verifyKeys(path, code) {
  const source = ts.createSourceFile(path, code, ts.ScriptTarget.Latest, true)
  const hooks = new Set(["useQuery", "queryOptions", "useInfiniteQuery", "useSuspenseQuery"])
  for (const statement of source.statements) {
    if (!ts.isImportDeclaration(statement)) continue
    const named = statement.importClause?.namedBindings
    if (!named || !ts.isNamedImports(named)) continue
    for (const item of named.elements) if (hooks.has(item.propertyName?.text)) hooks.add(item.name.text)
  }
  function visit(node) {
    if (ts.isCallExpression(node)) {
      const fn = node.expression
      const name = ts.isPropertyAccessExpression(fn) ? fn.name.text : fn.getText(source)
      const first = node.arguments[0]
      if (name === "tenantQueryKey" && (!first || !ts.isIdentifier(first) || !/tenant/i.test(first.text)))
        throw Error("missing-tenant in " + path)
      if (hooks.has(name)) {
        const key =
          first &&
          ts.isObjectLiteralExpression(first) &&
          first.properties.find((p) => ts.isPropertyAssignment(p) && p.name.getText(source) === "queryKey")
        if (
          !key ||
          !ts.isCallExpression(key.initializer) ||
          key.initializer.expression.getText(source) !== "tenantQueryKey" ||
          first.properties.slice(first.properties.indexOf(key) + 1).some(ts.isSpreadAssignment)
        )
          throw Error("unscoped-query in " + path)
      }
    }
    ts.forEachChild(node, visit)
  }
  visit(source)
}
const root = process.argv[2] ?? fileURLToPath(new URL("../../apps/web/", import.meta.url))
const read = (path) => readFileSync(join(root, path), "utf8")
const tokens = read("styles/tokens.css")
if (!tokens.includes("--primary: #414f41;") || /#229914\b/i.test(tokens))
  throw Error("Use the approved olive primary and accessible success tokens.")
for (const area of ["app", "components", "features", "lib", "server"]) {
  const folder = join(root, area)
  if (!existsSync(folder)) continue
  for (const path of readdirSync(folder, { recursive: true }).filter((path) =>
    /\.(?:tsx?|mjs|css)$/.test(path),
  )) {
    const code = readFileSync(join(folder, path), "utf8")
    if (/\bNEXT_PUBLIC_\w*(SECRET|KEY|TOKEN|PASSWORD)/i.test(code)) throw Error("public-secret in " + path)
    if (["app", "components"].includes(area) && /#[\da-f]{3,8}\b|\b(?:rgba?|hsla?)\s*\(/i.test(code))
      throw Error("raw-color in " + path)
    if (/\.(tsx?|mjs)$/.test(path)) verifyKeys(path, code)
  }
}
console.log("Verified design tokens and scoped query keys.")
