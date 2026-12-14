{{ config(materialized='incremental', unique_key='business_key', incremental_strategy='delete+insert') }}
with resolved as (
    select t.*, m.version_key as manufacturer_version,
           sha256(to_json([t.business_key, cast(t.revision as varchar)])) as award_key
    from {{ ref('int_tender_revision_history') }} t
    left join {{ ref('dim_manufacturer') }} m on t.manufacturer_id = m.business_key
         and t.effective_date >= m.valid_from and (m.valid_to is null or t.effective_date < m.valid_to)
)
select * from resolved r
{% if is_incremental() %}
where business_key in (
    select business_key from (select * from resolved except select * from {{ this }})
    union
    select business_key from (select * from {{ this }} except select * from resolved)
)
{% endif %}
