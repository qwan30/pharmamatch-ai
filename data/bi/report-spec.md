# Analyst view of historical awards

Every page carries the synthetic disclosure, release ID, source, observation date, filter context and an accessible tabular alternative. Use descriptive titles and direct labels. Show unknown values in text and never rely on color alone. Keep an empty page explicit when no measurements have been supplied.

| Page | Visuals and filters | Drill-through and checks |
|---|---|---|
| Overview | Decision and line counts with monthly values by source, currency, tax and reported or derived basis | Open mart_award_lines by decision ID. Show “Historical synthetic awards. No delivery or payment evidence.” |
| Price intelligence | Median, Q1, Q3 and spread by SKU, pack size, source, unit, tax, currency and month | Show sample count, previous count, original price and pack. Excluded rows keep an exclusion reason. Suppress rankings for sparse cohorts. |
| Supplier intelligence | Awardee share bar chart with unknown category and scoped HHI | Show scope denominator, decision, reporting basis and evidence locator. This is not market share. |
| Regional procurement | Monthly values by historical region and buyer | Show source and line. Keep unknown region distinct. |
| Data quality | Source-level identity status, missing price, last observation and price exclusion counts | Open the quality profile from the same release for raw rows, rejected rows, source schema and issue owner. Never show unredacted reject samples. |
| AI evaluation | Eligible measured metrics, confidence bounds, latency, cost and gate outcome | Filter to one cohort, corpus, run and config. Present numerator and denominator. Empty means waiting for measured evidence. |
| Pipeline operations | Run state, input volume, accepted and rejected rows, retries and observed duration | Inspect the approved run and trace IDs. Missing telemetry does not mean success. |

Use the [metric definitions](../../docs/data/metric-glossary.md), [reconciliation queries](queries/reconcile.sql), and [import instructions](import-guide.md).
