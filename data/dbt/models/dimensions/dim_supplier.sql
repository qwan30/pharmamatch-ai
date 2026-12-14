select distinct supplier_id from {{ ref('stg_observations') }} where supplier_id is not null
