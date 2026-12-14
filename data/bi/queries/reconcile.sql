select source_id, currency, tax_basis, amount_basis, count(distinct decision_id) as decisions,
       count(*) as lines, sum(award_value) as amount
from mart_award_lines
group by all order by all;

select period_start, sku_id, unit, pack_size, currency, tax_basis, source_id, sample_count,
       median_price, q1_price, q3_price, iqr_price, spread, sample_status
from mart_price_intelligence
order by all;

select source_id, currency, tax_basis, amount_basis, period_start, supplier_id,
       awarded_value, scope_total, value_share, hhi_with_unknown_bucket
from mart_supplier_intelligence
order by all;

select * from mart_regional_procurement order by all;
select * from mart_data_quality order by all;
select * from mart_identity_coverage order by all;
select * from mart_ai_performance order by all;
select * from mart_pipeline_operations order by all;
select award_key, source_id, decision_id, line_id, source_record_key, content_sha256,
       evidence_refs, exclusion_reason from mart_award_lines order by award_key;
