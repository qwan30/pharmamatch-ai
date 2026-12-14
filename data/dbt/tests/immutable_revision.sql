select business_key, revision
from {{ ref('stg_observations') }} where kind = 'award'
group by business_key, revision
having count(distinct to_json(struct_pack(
    status := status, decision_id := decision_id, line_id := line_id, qty := quantity,
    price := unit_price, amount := reported_value, currency := currency, tax := tax_basis,
    supplier := supplier_id, buyer := buyer_id, sku := sku_id, pack_size := pack_size,
    unit := unit, day := decision_date, effective := effective_date, identity_status := identity_status,
    manufacturer := manufacturer_id, region := region, registration := registration_id
))) > 1
