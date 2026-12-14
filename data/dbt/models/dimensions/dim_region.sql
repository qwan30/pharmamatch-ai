select distinct region from {{ ref('stg_observations') }} where region is not null
