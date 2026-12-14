select source_id, identity_status, exclusion_reason, count(*) as lines,
       max(observed_at) as last_observed, count(*) filter(where unit_price is null) as missing_price
from {{ ref('int_tender_current') }} group by all
