select *,
    cast((cast(unit_price * 1000000 as hugeint) + pack_size // 2) // pack_size
         * cast(0.000001 as decimal(7, 6)) as decimal(38,6)) as normalized_price
from {{ ref('int_tender_current') }} where exclusion_reason is null
