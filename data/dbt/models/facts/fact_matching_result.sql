select source_id, source_record_key, content_sha256, record_hash, evidence_refs,
       business_key, revision, sku_id, identity_status, parser_version, observed_at,
       'SOURCE_ASSERTION' as decision_path
from {{ ref('stg_observations') }}
