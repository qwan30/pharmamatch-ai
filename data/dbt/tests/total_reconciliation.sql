with facts as (
    select source_id, currency, tax_basis, amount_basis, count(*) as lines, sum(award_value) as amount
    from {{ ref('int_tender_current') }} group by all
),
marts as (
    select source_id, currency, tax_basis, amount_basis, sum(lines) as lines, sum(awarded_value) as amount
    from {{ ref('mart_overview') }} group by all
)
(select * from facts except select * from marts)
union all
(select * from marts except select * from facts)
