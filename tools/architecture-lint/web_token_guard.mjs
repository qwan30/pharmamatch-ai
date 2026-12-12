import { readFileSync, readdirSync, existsSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { join } from "node:path"
const root = fileURLToPath(new URL("../../apps/web/", import.meta.url))
const read = (path) => readFileSync(join(root, path), "utf8")
const tokens = read("styles/tokens.css")
if (!tokens.includes("--primary: #414f41;") || /#229914\b/i.test(tokens))
  throw Error("Use the approved olive primary and accessible success tokens.")
const folder = join(root, "lib/query")
if (existsSync(folder)) {
  for (const path of readdirSync(folder, { recursive: true }).filter((path) => /\.tsx?$/.test(path))) {
    const code = readFileSync(join(folder, path), "utf8")
    for (const query of code.matchAll(/queryKey\s*:\s*\[([^\]]+)\]/g)) {
      if (
        !query[1]
          .split(",")
          .slice(0, 2)
          .some((part) => part.trim() === "activeTenantId")
      )
        throw Error("Missing tenant scope in " + path)
    }
  }
}
console.log("Verified design tokens and scoped query keys.")
