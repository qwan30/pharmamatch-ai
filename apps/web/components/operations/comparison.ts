import { z } from "zod"
import type { EvalRun } from "@/lib/core.generated"

export const variantNames = [
  "exact_only", "fuzzy_only", "bm25_only", "dense_only",
  "hybrid_rrf", "hybrid_rerank", "hybrid_rerank_gates", "calibrated_policy",
] as const

const count = z.int().nonnegative()
const rate = z.number().min(0).max(1).nullable()
const digest = z.string().regex(/^[0-9a-f]{64}$/)
const metrics = z.object({
  rows: count,
  uniquely_matchable: count,
  top_1: rate,
  recall_at_k: rate,
  mrr: rate,
  review_rows: count,
  retrieved_without_unique_label: count,
}).refine((m) =>
  m.uniquely_matchable <= m.rows && m.review_rows <= m.rows &&
  m.retrieved_without_unique_label <= m.rows - m.uniquely_matchable &&
  [m.top_1, m.recall_at_k, m.mrr].every((n) => (n === null) === (m.uniquely_matchable === 0)),
)
const variant = z.object({
  overall: metrics,
  slices: z.record(z.string().regex(/^(case_type|language|noise):[a-z0-9_-]{1,80}$/), metrics),
})
const decisions = z.object({
  decisions: count,
  precision: rate,
  errors: count.optional(),
  missed_exact: count.optional(),
  independent_components: count.optional(),
  component_failures: count.optional(),
  cp95_lower: rate.optional(),
  group_bootstrap_lower: rate.optional(),
})
const comparison = z.object({
  suite: z.literal("matching-comparison"),
  profile: z.literal("development"),
  model_mode: z.literal("stub"),
  calibrated_auto_enabled: z.literal(false),
  release_eligible: z.literal(false),
  candidate_gate: z.literal("NOT_ELIGIBLE"),
  safety_verdict: z.enum(["PASS", "FAIL"]),
  split: z.literal("test"),
  top_k: z.int().positive(),
  model: z.string().min(1).max(150),
  provider_calls: count,
  tokens: count,
  compute_latency_ms: z.object({ p50: z.number().nonnegative(), p95: z.number().nonnegative() }),
  commit_sha: z.string().regex(/^[0-9a-f]{40}$/),
  dataset_sha256: digest,
  config_sha256: digest,
  runner_sha256: digest,
  runtime_sha256: digest,
  gates_sha256: digest,
  data_lock_sha256: digest,
  variants: z.record(z.enum(variantNames), variant),
  decision_paths: z.object({ VERIFIED_IDENTIFIER: decisions, CALIBRATED_AUTO: decisions }),
})

export type Comparison = z.infer<typeof comparison>

export function readComparison(run: EvalRun): Comparison | undefined {
  const parsed = comparison.safeParse(run.manifest)
  if (!parsed.success) return
  const data = parsed.data
  if (run.commitSha !== data.commit_sha || run.datasetSha256 !== data.dataset_sha256 ||
      run.configSha256 !== data.config_sha256) return
  const baseline = data.variants.exact_only
  const slices = Object.keys(baseline.slices)
  if (!slices.length) return
  for (const current of Object.values(data.variants)) {
    if (current.overall.rows !== baseline.overall.rows ||
        current.overall.uniquely_matchable !== baseline.overall.uniquely_matchable ||
        Object.keys(current.slices).length !== slices.length ||
        slices.some((key) => current.slices[key]?.rows !== baseline.slices[key].rows ||
          current.slices[key].uniquely_matchable !== baseline.slices[key].uniquely_matchable)) return
  }
  return data
}
