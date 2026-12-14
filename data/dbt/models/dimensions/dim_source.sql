select distinct source_id, schema_version, data_classification from {{ ref('stg_observations') }}
