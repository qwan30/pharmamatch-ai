import { defineConfig } from "@playwright/test"
const baseURL = process.env.PM_TEST_URL ?? "http://127.0.0.1:3147"
if (!/^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(baseURL))
  throw new Error("Tests use a local synthetic workspace.")
export default defineConfig({
  testDir: ".",
  testMatch: /.*\.spec\.ts/,
  outputDir: "../test-results",
  fullyParallel: true,
  workers: 2,
  timeout: 60000,
  expect: { timeout: 10000 },
  retries: 0,
  reporter: "list",
  use: {
    baseURL,
    channel: process.env.PM_BROWSER ?? "chrome",
    locale: "en-US",
    reducedMotion: "reduce",
    timezoneId: "Asia/Ho_Chi_Minh",
    viewport: { width: 1440, height: 900 },
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
  webServer: process.env.PM_TEST_URL
    ? undefined
    : {
        command: "corepack pnpm@9.15.9 start --port 3147",
        cwd: "..",
        env: { PHARMAMATCH_DEMO: "1" },
        url: baseURL,
        timeout: 120000,
        reuseExistingServer: false,
      },
})
