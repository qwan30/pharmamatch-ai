const config = {
  ignoreFiles: ["styles/tokens.css"],
  rules: {
    "color-no-hex": true,
    "function-disallowed-list": ["rgb", "rgba", "hsl", "hsla", "oklch", "lab", "lch"],
  },
}
export default config
