select run_id, dag, status, started_at, ended_at, input_rows, accepted_rows, rejected_rows,
       retries, input_bytes, snapshot_id, trace_id
from {{ ref('fact_pipeline_run') }}
