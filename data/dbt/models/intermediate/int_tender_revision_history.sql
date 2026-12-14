with ranked as (
    select *,
        row_number() over (
            partition by business_key, revision
            order by observed_at, source_id, content_sha256, source_record_key, record_hash
        ) as publication_order
    from {{ ref('stg_observations') }}
    where kind = 'award'
),
dedup as (
    select * exclude (publication_order) from ranked where publication_order = 1
)
select *,
    max(revision) over (partition by business_key) = revision as is_current,
    lead(effective_date) over (partition by business_key order by revision) as valid_to,
    case when quantity is not null and unit_price is not null
              and unit = 'BOX' and currency is not null then quantity * unit_price end as derived_value
from dedup
