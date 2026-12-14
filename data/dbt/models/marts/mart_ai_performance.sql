select run_id, config_id, suite, cohort, corpus_class, metric, numerator, denominator,
       metric_value, confidence_low, confidence_high, latency_p95_ms, cost, verdict
from {{ ref('fact_ai_evaluation') }} where corpus_class='SYNTHETIC'
