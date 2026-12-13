import { defineConfig, globalIgnores } from "eslint/config"
import next from "eslint-config-next/core-web-vitals"
import typescript from "eslint-config-next/typescript"
import jsxA11y from "eslint-plugin-jsx-a11y"
const rawColor =
  /(#[0-9a-f]{3,8}\b|\b(?:rgb|rgba|hsl|hsla|oklch)\s*\(|\b(?:bg|text|border|ring|fill|stroke)-\[#)/i
const designColors = {
  meta: { type: "problem", schema: [] },
  create(context) {
    function check(node, value) {
      if (typeof value === "string" && rawColor.test(value))
        context.report({ node, message: "Choose a semantic token from styles/tokens.css." })
    }
    return {
      Literal(node) {
        check(node, node.value)
      },
      TemplateElement(node) {
        check(node, node.value.raw)
      },
    }
  },
}
export default defineConfig([
  ...next,
  ...typescript,
  {
    files: ["app/**/*.{tsx,ts}", "components/**/*.{tsx,ts}", "features/**/*.{tsx,ts}"],
    plugins: { pharmamatch: { rules: { "no-raw-design-colors": designColors } } },
    rules: {
      ...jsxA11y.flatConfigs.strict.rules,
      "jsx-a11y/no-noninteractive-tabindex": ["error", { roles: ["region", "log", "tabpanel"] }],
      "jsx-a11y/label-has-associated-control": [
        "error",
        { controlComponents: ["SkuSelect", "SupplierFilter"] },
      ],
      "pharmamatch/no-raw-design-colors": "error",
      "no-restricted-syntax": [
        "error",
        {
          selector:
            "JSXAttribute[name.name='style'] Property[key.name=/^(color|background|backgroundColor|borderColor|fill|stroke)$/]",
          message: "Apply a semantic color class.",
        },
        {
          selector:
            "CallExpression[callee.name='parseFloat'] Identifier[name=/(vnd|price|total|tax|subtotal|discount|amount)/i]",
          message: "Use integer VND amounts.",
        },
      ],
    },
  },
  {
    files: ["**/*.{ts,tsx}"],
    rules: { "@typescript-eslint/no-explicit-any": "error", "react/no-danger": "error" },
  },
  globalIgnores([
    ".next/**",
    "next-env.d.ts",
    "playwright-report/**",
    "test-results/**",
    "lib/generated.ts",
    "lib/core.generated.ts",
  ]),
])
