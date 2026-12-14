select business_key
from {{ ref('dim_manufacturer') }}
group by business_key
having sum(case when is_current then 1 else 0 end) <> 1
    or count(*) <> count(distinct valid_from)
    or bool_or(valid_to <= valid_from)
