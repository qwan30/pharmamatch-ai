select *,
       coalesce(reported_value, derived_value) as award_value,
       case when reported_value is not null then 'REPORTED'
            when derived_value is not null then 'DERIVED' else 'UNKNOWN' end as amount_basis,
       case when identity_status <> 'VERIFIED' or sku_id is null then 'UNRESOLVED_SKU'
            when pack_size is null or pack_size <= 0 then 'UNKNOWN_PACK'
            when unit is distinct from 'BOX' then 'UNKNOWN_UNIT'
            when currency is null or currency in ('UNKNOWN', '') then 'UNKNOWN_CURRENCY'
            when tax_basis is null or tax_basis not in ('NET', 'GROSS') then 'UNKNOWN_TAX'
            when unit_price is null then 'UNKNOWN_PRICE'
            when decision_date is null then 'UNKNOWN_PERIOD' end as exclusion_reason
from {{ ref('fact_tender_award') }}
where is_current and status = 'AWARDED'
