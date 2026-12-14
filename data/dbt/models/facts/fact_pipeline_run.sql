select * from {{ source('silver', 'pipeline_run') }}
