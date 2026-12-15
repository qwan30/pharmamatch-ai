-- name: LookupMatchJob :one
SELECT entity_id, stage, state, payload, lease_owner, fence_token,
       (lease_until IS NOT NULL AND lease_until > clock_timestamp())::boolean AS lease_valid
FROM jobs WHERE id = $1;

-- name: LookupMatchExact :many
WITH requested AS (
 SELECT substring(r.key from 3) AS code, substring(r.key from 1 for 1) AS kind
 FROM unnest(sqlc.arg(keys)::text[]) AS r(key)
)
SELECT r.code::text AS code, r.kind::text AS kind, p.id AS sku_id
FROM requested r
JOIN product_skus p ON r.kind = 'S' AND upper(btrim(p.sku_code)) = r.code
WHERE p.tenant_id = sqlc.arg(tenant_id)::uuid AND p.status = 'ACTIVE'
UNION
SELECT r.code::text, r.kind::text, p.id
FROM requested r
JOIN product_identifiers pi ON r.kind = 'B' AND upper(btrim(pi.value)) = r.code
JOIN product_skus p ON p.tenant_id = pi.tenant_id AND p.id = pi.sku_id
WHERE pi.tenant_id = sqlc.arg(tenant_id)::uuid AND p.status = 'ACTIVE'
  AND pi.verified AND pi.revoked_at IS NULL AND pi.kind IN ('BARCODE', 'GTIN')
UNION
SELECT r.code::text, r.kind::text, p.id
FROM requested r
JOIN supplier_sku_mappings sm ON r.kind = 'S' AND upper(sm.supplier_sku_code) = r.code
JOIN product_skus p ON p.tenant_id = sm.tenant_id AND p.id = sm.sku_id
JOIN sku_revisions revision ON revision.tenant_id = p.tenant_id AND revision.id = p.current_revision_id
WHERE sm.tenant_id = sqlc.arg(tenant_id)::uuid
  AND sm.supplier_id = NULLIF(sqlc.arg(supplier_id)::text, '')::uuid AND sm.status = 'VERIFIED'
  AND p.status = 'ACTIVE' AND p.current_revision_id = sm.sku_revision_id
  AND revision.identity_signature = sm.identity_signature;

-- name: LookupMatchFuzzy :many
SELECT requested.ordinal::int AS ordinal, candidates.sku_id
FROM unnest(sqlc.arg(terms)::text[]) WITH ORDINALITY AS requested(term, ordinal)
CROSS JOIN LATERAL (
 SELECT hits.sku_id, min(hits.distance)::real AS distance
 FROM (
  (SELECT r.sku_id, lower(r.brand) <-> requested.term AS distance
   FROM sku_revisions r
   WHERE r.tenant_id = sqlc.arg(tenant_id)::uuid AND r.active AND requested.term <> ''
    AND r.id = (SELECT p.current_revision_id FROM product_skus p
                WHERE p.tenant_id = r.tenant_id AND p.id = r.sku_id AND p.status = 'ACTIVE')
   ORDER BY lower(r.brand) <-> requested.term LIMIT 60)
  UNION ALL
  (SELECT r.sku_id, lower(r.generic_name) <-> requested.term AS distance
   FROM sku_revisions r
   WHERE r.tenant_id = sqlc.arg(tenant_id)::uuid AND r.active AND requested.term <> ''
    AND r.id = (SELECT p.current_revision_id FROM product_skus p
                WHERE p.tenant_id = r.tenant_id AND p.id = r.sku_id AND p.status = 'ACTIVE')
   ORDER BY lower(r.generic_name) <-> requested.term LIMIT 60)
  UNION ALL
  (SELECT a.sku_id, min(a.normalized_alias <-> requested.term)::real AS distance
   FROM product_aliases a
   WHERE a.tenant_id = sqlc.arg(tenant_id)::uuid AND a.status = 'VERIFIED' AND requested.term <> ''
    AND a.normalized_alias % requested.term
    AND (a.supplier_id IS NULL OR a.supplier_id = NULLIF(sqlc.arg(supplier_id)::text, '')::uuid)
    AND (SELECT p.status FROM product_skus p WHERE p.tenant_id = a.tenant_id AND p.id = a.sku_id) = 'ACTIVE'
   GROUP BY a.sku_id
   ORDER BY min(a.normalized_alias <-> requested.term), a.sku_id LIMIT 60)
 ) hits
 WHERE hits.distance <= 0.7
 GROUP BY hits.sku_id
 ORDER BY min(hits.distance) ASC, hits.sku_id ASC
 LIMIT 30
) candidates
ORDER BY requested.ordinal, candidates.distance ASC, candidates.sku_id ASC;

-- name: ListCurrentMatchSkus :many
SELECT
 p.id AS sku_id,
 p.current_revision_id AS sku_revision_id,
 r.revision_no AS sku_revision_no,
 p.sku_code,
 r.brand,
 r.generic_name,
 r.dosage_form,
 r.route,
 r.release_type,
 COALESCE(m.code, '') AS manufacturer_code,
 r.order_unit,
 r.base_unit,
 r.base_units_per_order_pack,
 p.status,
 r.identity_signature
FROM product_skus p
JOIN sku_revisions r ON r.tenant_id = p.tenant_id AND r.id = p.current_revision_id
LEFT JOIN manufacturers m ON m.tenant_id = r.tenant_id AND m.id = r.manufacturer_id
WHERE p.id = ANY(sqlc.arg(sku_ids)::uuid[]) AND p.status = 'ACTIVE' AND r.active
ORDER BY p.id ASC;
