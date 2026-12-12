type Decision = "baseline" | "candidate"
export type EvaluationCase = {
  code: string
  evidence: string
  expected: string | null
  slice: "exact" | "noise" | "conflict" | "missing"
  baseline: string | null
  candidate: string | null
  reason: string
}
export type Evaluation = { id: string; at: string; dataset: string; code: string; cases: EvaluationCase[] }

function lower95(correct: number, n: number) {
  if (!n) return null
  if (!correct) return 0
  if (correct === n) return Math.pow(0.05, 1 / n)
  let low = 0,
    high = 1
  for (let iteration = 0; iteration < 54; iteration++) {
    const p = (low + high) / 2
    let term = p ** n,
      tail = term
    for (let k = n; k > correct; k--) {
      term *= (k * (1 - p)) / ((n - k + 1) * p)
      tail += term
    }
    if (tail < 0.05) low = p
    else high = p
  }
  return low
}
export function summarize(rows: EvaluationCase[], variant: Decision) {
  const accepted = rows.filter((row) => row[variant] !== null)
  const correct = accepted.filter((row) => row[variant] === row.expected).length
  const eligible = rows.filter((row) => row.expected !== null).length
  return {
    n: rows.length,
    eligible,
    accepted: accepted.length,
    correct,
    unsafe: accepted.length - correct,
    precision: accepted.length ? correct / accepted.length : null,
    coverage: eligible ? correct / eligible : null,
    lower: lower95(correct, accepted.length),
  }
}
