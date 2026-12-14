with totals as (
    select date_trunc('month', decision_date)::date as period_start, supplier_id, source_id,
           currency, tax_basis, amount_basis, count(*) as lines, sum(award_value) as awarded_value
    from {{ ref('int_tender_current') }}
    group by all
),
shares as (
    select *, sum(awarded_value) over (partition by period_start, source_id, currency, tax_basis, amount_basis)
        as scope_total,
        awarded_value / nullif(scope_total, 0) as value_share
    from totals
)
select *, sum(value_share * value_share) over (
    partition by period_start, source_id, currency, tax_basis, amount_basis
) as hhi_with_unknown_bucket
from shares
