{{ config(materialized='incremental', unique_key='business_key', incremental_strategy='delete+insert') }}
with observed as (
    select manufacturer_id, manufacturer_name, effective_date, observed_at,
           row_number() over (
               partition by manufacturer_id, effective_date
               order by observed_at desc, revision desc, record_hash desc
           ) as priority
    from {{ ref('stg_observations') }}
    where effective_date is not null and kind <> 'rfq'
),
timeline as (
    select *,
        lag(manufacturer_name) over (
            partition by manufacturer_id order by effective_date
        ) as prior_name
    from observed where priority = 1
),
versions as (
    select manufacturer_id as business_key, manufacturer_name, effective_date as valid_from,
           observed_at as observed_from
    from timeline where manufacturer_name is distinct from prior_name
),
history as (
    select *,
           sha256(to_json([business_key, manufacturer_name])) as record_hash,
           sha256(to_json([business_key, cast(valid_from as varchar)])) as version_key,
           lead(valid_from) over p as valid_to, lead(observed_from) over p as observed_to
    from versions
    window p as (partition by business_key order by valid_from)
),
output as (
    select *, valid_to is null as is_current, 'KNOWN' as time_quality from history
)
select * from output o
{% if is_incremental() %}
where business_key in (
    select business_key from (select * from output except select * from {{ this }})
    union
    select business_key from (select * from {{ this }} except select * from output)
)
{% endif %}
