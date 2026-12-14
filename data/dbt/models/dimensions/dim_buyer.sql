select distinct buyer_id from {{ ref('stg_observations') }} where buyer_id is not null
