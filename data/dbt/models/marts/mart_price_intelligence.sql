with ranked as (
    select *, date_trunc('month', decision_date)::date as period_start,
           row_number() over p as position,
           count(*) over (partition by sku_id, pack_size, unit, currency, tax_basis,
                          source_id, date_trunc('month', decision_date)) as n
    from {{ ref('fact_drug_price') }}
    window p as (partition by sku_id, pack_size, unit, currency, tax_basis,
                 source_id, date_trunc('month', decision_date)
                 order by normalized_price, award_key)
),
quantiles as (
    select sku_id, pack_size, unit, currency, tax_basis, source_id, period_start,
           n as sample_count, max(normalized_price) - min(normalized_price) as spread,
           {% for label, k in [('q1_price',1), ('median_price',2), ('q3_price',3)] %}
           sum(case
               when position = 1 + ((n-1)*{{ k }})//4
                 then normalized_price * (4 - ((n-1)*{{ k }})%4)
               when position = 2 + ((n-1)*{{ k }})//4
                 then normalized_price * (((n-1)*{{ k }})%4)
               end) * 0.25 as {{ label }}{% if not loop.last %},{% endif %}
           {% endfor %}
    from ranked group by sku_id, pack_size, unit, currency, tax_basis, source_id, period_start, n
)
select *, q3_price-q1_price as iqr_price,
       case when sample_count<2 then 'INSUFFICIENT' else 'DESCRIPTIVE' end as sample_status,
       lag(median_price) over p as previous_observed_median, lag(sample_count) over p as previous_n,
       (median_price-previous_observed_median)/nullif(previous_observed_median,0) as relative_change
from quantiles
window p as (partition by sku_id, pack_size, unit, currency, tax_basis, source_id order by period_start)
