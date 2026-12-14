select source_id, identity_status, count(*) as lines,
       sum(count(*)) over (partition by source_id) as source_lines
from {{ ref('fact_matching_result') }} group by source_id, identity_status
