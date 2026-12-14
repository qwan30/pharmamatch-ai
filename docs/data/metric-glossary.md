# Historical procurement measures

This is a local synthetic exercise. An award records a decision. It establishes neither a current offer nor a delivery or payment. The measured population is the authorized source snapshot identified by the release manifest.

| Measure | Scope and computation |
|---|---|
| Decisions and lines | Latest revision per business key, only AWARDED. Count distinct decision IDs inside a source and count lines separately. A decision can cross groups. Recalculate distinct counts from lines when filters change. |
| Award value | The reported amount takes precedence. The derived amount uses exact quantity times unit price for the known ordering unit and currency. Break totals down by month, source, currency, tax and amount basis. Keep unknowns null and separate from zero. |
| Comparable price | Requires verified identity, SKU, positive pack size, BOX, price, known tax, currency and decision date. Keep original price and pack divisor. Divide integer millionths by pack size with half-up rounding to six decimal places. Incompatible cohorts remain separate. |
| Price distribution | Unweighted inclusive quartiles interpolate on the six-decimal normalized observations. Median is Q2. IQR is Q3 minus Q1. Spread is max minus min. Group by source, month, exact SKU, pack, unit, tax and currency. A singleton is flagged insufficient and should not be ranked. |
| Relative change | Current median minus previous observed monthly median, divided by that previous median for the same cohort. Missing and zero baselines return null. Display both sample counts. |
| Supplier share and HHI | Awarded amount for each awardee divided by the scoped total, grouped by source, month, tax, currency and amount basis. Group unknown suppliers together, display their share and include the group once in HHI. Sum squared shares on a 0 to 1 scale. Zero total means null. The denominator measures the observed sample only. |
| Region | Historical buyer region as reported. Never infer demand, location of delivery or current geography. |
| Identity coverage | Count lines by source and identity status. Divide verified by all accepted source lines. Fixture assertions measure coverage, not model accuracy. |
| Quality | Reconcile the upstream profile of rejects and duplicates separately. The quality mart counts exclusions from price analysis within current awards. Last observed time measures the input, not the publication time. |
| AI and operations | Show only the provided synthetic metrics and run evidence, retaining metric, suite, cohort, model config, denominator and verdict. Missing measurements stay empty. |

## History and comparison

Silver is a complete immutable input set for each build, including historical revisions. A cancellation is a new revision. Missing rows do not imply withdrawal. The incremental path requires the entire previous key set. Where authorized history must be removed, revoke the old publication before rebuilding from approved inputs with no prior database.

Award date and observation time are separate. The manufacturer history uses half-open effective intervals. Within each effective day the latest observation wins, then revision and record hash break ties. Unknown effective dates remain in the observation table without a guessed effective interval. Use the pinned release to reproduce what was known at a given observation time. Do not infer active registration status from manufacturer history.

The SQL and extract manifest are specific to DuckDB. BigQuery credentials, adapter SQL parity, regional controls and cost review remain pending. The example cloud profile is configuration only.
