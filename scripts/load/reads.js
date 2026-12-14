import http from "k6/http"
import exec from "k6/execution"
import { sleep } from "k6"
import { Rate, Trend, Counter } from "k6/metrics"

const paths = ["catalog/skus", "purchase-orders", "inventory/stock"]
const accounts = ["admin", "buyer", "manager"]
const failures = new Rate("invalid_reads")
const limited = new Counter("rate_limited")
const timings = {}
const samples = {}
const thresholds = { invalid_reads: ["rate==0"], http_req_failed: ["rate==0"] }
const scenarios = {}
const key = (stage, path) => stage + "_" + path.replace(/[-/]/g, "_")
let start = 0
for (const stage of JSON.parse(__ENV.PM_SCHEDULE)) {
  scenarios[stage.name] = {
    executor: "constant-vus", vus: stage.vus, duration: stage.duration + "s",
    startTime: start + "s", gracefulStop: "6s",
  }
  start += stage.duration + 6
  if (stage.name === "warmup") continue
  for (const path of paths) {
    const name = key(stage.name, path)
    timings[name] = new Trend(name, true)
    if (["steady", "stress", "soak"].includes(stage.name)) {
      samples[name] = new Counter(name + "_samples")
      thresholds[name] = ["p(95)<=300"]
      thresholds[name + "_samples"] = ["count>=" + Math.floor(stage.vus * stage.duration / 30)]
    }
  }
}
export const options = {
  scenarios, thresholds, maxRedirects: 0, summaryTrendStats: ["min", "med", "p(95)", "p(99)", "max", "count"],
}

let token
let renewAt = 0
let lastStage
export default function () {
  const stage = exec.scenario.name
  const offset = exec.vu.idInTest - 1
  if (lastStage !== stage) {
    lastStage = stage
    sleep((offset % 25) * 0.2)
  }
  if (Date.now() >= renewAt) {
    const login = http.post("http://127.0.0.1:8180/realms/pharmamatch/protocol/openid-connect/token", {
      grant_type: "password", client_id: "pm-integration", username: accounts[offset % 3],
      password: __ENV.PM_LOAD_PASSWORD,
    }, {timeout: "10s"})
    token = login.status === 200 && login.json("access_token")
    if (!token) {
      failures.add(true)
      sleep(5)
      return
    }
    renewAt = Date.now() + 180000
  }
  const path = paths[(offset + exec.vu.iterationInScenario) % paths.length]
  const result = http.get("http://127.0.0.1:8181/api/v1/" + path + "?limit=25", {
    headers: { Authorization: "Bearer " + token, "X-Organization-Id": "11111111-1111-4111-8111-111111111111" },
    timeout: "5s",
  })
  let valid = false
  if (result.status === 200) {
    try {
      const rows = result.json("data")
      valid = Array.isArray(rows) && rows.length > 0 && rows.length <= 25 && rows.every(row => {
        if (path === "catalog/skus") return row.id && row.skuCode && row.revisionId
        if (path === "purchase-orders") return row.id && row.currency === "VND" && /^\d+$/.test(row.totalVnd)
        return row.skuId && row.warehouseId && Number.isSafeInteger(row.availableBaseUnits)
      })
    } catch { valid = false }
  }
  failures.add(!valid)
  limited.add(result.status === 429 ? 1 : 0)
  if (valid && stage !== "warmup") {
    timings[key(stage, path)].add(result.timings.duration)
    samples[key(stage, path)]?.add(1)
  }
  sleep(5)
}

export function handleSummary(data) {
  return { "summary.json": JSON.stringify(data.metrics, null, 2) }
}
