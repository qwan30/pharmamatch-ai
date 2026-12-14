select award_key from {{ ref('fact_tender_award') }}
where (effective_date is not null and valid_to is not null and effective_date > valid_to)
   or unit_price < 0 or quantity < 0 or reported_value < 0
   or (effective_date is not null and manufacturer_version is null)
   or status not in ('AWARDED','CANCELLED')
