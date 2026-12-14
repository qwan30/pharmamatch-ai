select distinct decision_date as calendar_date, year(decision_date) as yyyy,
       month(decision_date) as mm, quarter(decision_date) as qtr
from {{ ref('stg_observations') }} where decision_date is not null
