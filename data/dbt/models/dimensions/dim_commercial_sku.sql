select distinct sku_id, pack_size, unit,
    sha256(to_json([product_name, ingredient, strength, form, route,
       release_type, manufacturer_id])) as product_key
from {{ ref('stg_observations') }}
where identity_status='VERIFIED' and sku_id is not null and pack_size > 0
