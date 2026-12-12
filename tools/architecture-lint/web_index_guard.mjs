import { createRequire } from "node:module"
import { fileURLToPath } from "node:url"
import { join } from "node:path"

const root = fileURLToPath(new URL("../../apps/web/", import.meta.url))
const ts = createRequire(join(root, "package.json"))("typescript")
const config = ts.readConfigFile(join(root, "tsconfig.foundation.json"), ts.sys.readFile)
if (config.error) throw Error(config.error.messageText)
const parsed = ts.parseJsonConfigFileContent(config.config, ts.sys, root)
if (!parsed.options.strict || !parsed.options.noUncheckedIndexedAccess || !parsed.fileNames.length)
  throw Error("WP01 requires strict indexing on its TypeScript modules.")
const program = ts.createProgram(parsed.fileNames, parsed.options)
const diagnostics = [...parsed.errors, ...program.getOptionsDiagnostics()]
for (const file of parsed.fileNames) {
  const source = program.getSourceFile(file)
  if (!source) throw Error("Missing TypeScript module " + file)
  diagnostics.push(...program.getSemanticDiagnostics(source))
}
if (diagnostics.length) {
  console.error(
    ts.formatDiagnostics(diagnostics, {
      getCanonicalFileName: (p) => p,
      getCurrentDirectory: () => root,
      getNewLine: () => "\n",
    }),
  )
  process.exitCode = 1
} else console.log("Strict indexed access checked in", parsed.fileNames.length, "WP01 modules.")
