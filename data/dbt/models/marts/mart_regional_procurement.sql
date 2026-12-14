select date_trunc('month', decision_date)::date as period_start, region, buyer_id, source_id,
       currency, tax_basis, amount_basis, count(distinct decision_id) as decisions, count(*) as lines,
       sum(award_value) as awarded_value
from {{ ref('int_tender_current') }} group by all
