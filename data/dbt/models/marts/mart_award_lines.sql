select award_key, decision_id, line_id, revision, decision_date, supplier_id, buyer_id,
       region, source_id, source_record_key, content_sha256, evidence_refs, manufacturer_id,
       sku_id, pack_size, unit, identity_status, quantity, unit_price, reported_value,
       derived_value, amount_basis, award_value, currency, tax_basis, exclusion_reason
from {{ ref('int_tender_current') }}
