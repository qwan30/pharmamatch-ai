select distinct business_key, revision, decision_id, decision_date, line_id, buyer_id,
       registration_id, product_name, identity_status, quantity, unit, sku_id,
       source_id, source_record_key, content_sha256, evidence_refs
from {{ ref('stg_observations') }}
where kind = 'rfq'
qualify row_number() over (partition by business_key, revision order by observed_at, record_hash) = 1
