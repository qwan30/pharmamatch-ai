select date_trunc('month', decision_date)::date as period_start, source_id, currency, tax_basis,
       amount_basis, count(distinct decision_id) as decisions, count(*) as lines,
       count(distinct buyer_id) as buyers, sum(award_value) as awarded_value,
       count(*) filter(where exclusion_reason is not null) as excluded_from_price
from {{ ref('int_tender_current') }} group by all
