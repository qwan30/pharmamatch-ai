select distinct sha256(to_json([product_name, ingredient, strength, form, route,
       release_type, manufacturer_id])) as product_key, product_name, ingredient, strength, form,
       route, release_type, manufacturer_id
from {{ ref('stg_observations') }} where identity_status='VERIFIED'
