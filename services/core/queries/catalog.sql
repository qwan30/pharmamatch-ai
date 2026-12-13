-- name: SKUs :many
WITH candidates AS (
 SELECT s.id, s.status, s.version, r.snapshot, array_remove(ARRAY[
 CASE WHEN s.status='DRAFT' THEN 'MISSING_IDENTITY' END,
 CASE WHEN s.status='ARCHIVED' OR EXISTS(SELECT FROM product_aliases a WHERE a.sku_id=s.id AND a.status='STALE') OR
   EXISTS(SELECT FROM supplier_offers o JOIN offer_revisions v ON v.id=o.current_revision_id WHERE o.sku_id=s.id AND o.status='ACTIVE' AND v.sku_revision_id<>r.id)
   THEN 'STALE_REFERENCE' END,
 CASE WHEN r.identity_signature<>'' AND EXISTS(SELECT FROM sku_revisions b JOIN product_skus p ON p.current_revision_id=b.id
  WHERE p.id<>s.id AND p.status='ACTIVE' AND b.identity_signature=r.identity_signature) THEN 'DUPLICATE_SIGNATURE' END,
 CASE WHEN EXISTS(SELECT FROM product_aliases a JOIN product_aliases b ON a.normalized_alias=b.normalized_alias AND a.scope=b.scope
  WHERE a.sku_id=s.id AND b.sku_id<>s.id AND a.status IN ('PROPOSED','VERIFIED') AND b.status IN ('PROPOSED','VERIFIED')) THEN 'AMBIGUOUS_ALIAS' END,
 CASE WHEN EXISTS(SELECT FROM catalog_import_rows i WHERE i.sku_code=s.sku_code AND 'IDENTITY_CONFLICT'=ANY(i.issues) AND i.resolved_at IS NULL)
  THEN 'IDENTITY_CONFLICT' END
 ],NULL) AS flags
 FROM product_skus s JOIN sku_revisions r ON r.id=s.current_revision_id
 WHERE s.id>sqlc.arg(after_id)::uuid
 AND (sqlc.arg(status_filter)::text='' OR s.status=sqlc.arg(status_filter))
 AND (sqlc.arg(term)::text='' OR strpos(s.sku_code,sqlc.arg(term))>0 OR strpos(upper(r.brand),sqlc.arg(term))>0
  OR lower(r.brand) % lower(sqlc.arg(term)) OR strpos(upper(r.generic_name),sqlc.arg(term))>0
  OR EXISTS(SELECT FROM product_identifiers i WHERE i.sku_id=s.id AND i.verified AND i.revoked_at IS NULL AND i.value=sqlc.arg(term))
  OR EXISTS(SELECT FROM product_aliases a WHERE a.sku_id=s.id AND a.status='VERIFIED' AND a.identity_signature=r.identity_signature
    AND (a.normalized_alias % sqlc.arg(term) OR strpos(a.normalized_alias,sqlc.arg(term))>0)
    AND (a.supplier_id IS NULL OR EXISTS(SELECT FROM suppliers v WHERE v.id=a.supplier_id AND v.status='ACTIVE'))))
 AND strpos(upper(r.brand),sqlc.arg(brand_filter)::text)>0
 AND (sqlc.arg(form_filter)::text='' OR r.dosage_form=sqlc.arg(form_filter))
 AND (sqlc.arg(manufacturer)::text='' OR EXISTS (SELECT FROM manufacturers m WHERE m.id=r.manufacturer_id AND (m.code=sqlc.arg(manufacturer) OR strpos(upper(m.canonical_name),sqlc.arg(manufacturer))>0)))
 AND (sqlc.arg(pack_filter)::text='' OR r.order_unit=sqlc.arg(pack_filter) OR r.base_units_per_order_pack::text=sqlc.arg(pack_filter))
 AND ((sqlc.arg(ingredient)::text='' AND sqlc.arg(strength)::text='') OR EXISTS (
  SELECT FROM sku_components c JOIN ingredients i ON i.id=c.ingredient_id WHERE c.revision_id=r.id
  AND (i.code=sqlc.arg(ingredient) OR strpos(upper(i.canonical_name),sqlc.arg(ingredient))>0)
  AND (sqlc.arg(strength)='' OR trim_scale(c.amount)::text=sqlc.arg(strength) OR trim_scale(c.amount)::text||' '||c.unit=sqlc.arg(strength))))
)
SELECT (snapshot || jsonb_build_object('status',status,'version',version,'quality',flags))::jsonb AS item
 FROM candidates WHERE sqlc.arg(quality)::text='' OR sqlc.arg(quality)=ANY(flags)
 ORDER BY id LIMIT sqlc.arg(page_size)::int;

-- name: SKUState :one
SELECT s.id,s.sku_code,s.status,s.version,r.id AS revision_id,r.revision_no,r.identity_signature,r.snapshot
FROM product_skus s JOIN sku_revisions r ON r.id=s.current_revision_id WHERE s.id=$1;

-- name: SKUByCode :one
SELECT s.id,s.status,r.identity_signature,r.snapshot FROM product_skus s JOIN sku_revisions r ON r.id=s.current_revision_id WHERE s.sku_code=$1;

-- name: SKUHistory :many
SELECT snapshot FROM sku_revisions WHERE sku_id=sqlc.arg(sku_id)::uuid AND id>sqlc.arg(after_id)::uuid ORDER BY id LIMIT sqlc.arg(page_size)::int;

-- name: SKURevision :one
SELECT snapshot FROM sku_revisions WHERE sku_id=$1 AND revision_no=$2;

-- name: CheckTaxonomy :one
SELECT EXISTS (SELECT FROM manufacturers WHERE code=sqlc.arg(manufacturer)::text) AS known,
 (SELECT count(*) FROM ingredients WHERE code=ANY(sqlc.arg(codes)::text[])) AS ingredients;

-- name: IdentifierTaken :one
SELECT EXISTS(SELECT FROM product_identifiers i JOIN jsonb_array_elements(sqlc.arg(items)::jsonb) v
 ON i.kind=v->>'kind' AND i.value=v->>'value'
 WHERE i.verified AND i.revoked_at IS NULL AND (v->>'verified')::bool AND i.sku_id<>sqlc.arg(except_id)::uuid) AS taken;

-- name: NewFamily :exec
INSERT INTO product_families(tenant_id,code,label,normalized_key) VALUES($1,$2,$2,$2) ON CONFLICT DO NOTHING;

-- name: NewSKU :exec
INSERT INTO product_skus(tenant_id,id,sku_code,family_id,current_revision_id,status,created_by)
VALUES($1,$2,$3,(SELECT id FROM product_families WHERE code=sqlc.arg(family)::text),$4,$5,$6);

-- name: UpdateSKU :exec
UPDATE product_skus SET family_id=(SELECT id FROM product_families WHERE code=sqlc.arg(family)::text),
 current_revision_id=$1,status=$2,version=version+1,updated_at=now() WHERE product_skus.id=$3;

-- name: ArchiveSKU :exec
UPDATE product_skus SET status='ARCHIVED',version=version+1,updated_at=now() WHERE id=$1;

-- name: AddRevision :exec
INSERT INTO sku_revisions(tenant_id,id,sku_id,revision_no,brand,generic_name,dosage_form,route,release_type,manufacturer_id,
 base_unit,order_unit,base_units_per_order_pack,identity_signature,provenance,active,created_by,snapshot)
VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,(SELECT id FROM manufacturers WHERE code=sqlc.arg(manufacturer)::text),
 $10,$11,$12,$13,$14,$15,$16,$17);

-- name: AddComponents :exec
INSERT INTO sku_components(tenant_id,revision_id,ordinal,ingredient_id,amount,unit,denominator_amount,denominator_unit)
SELECT $1,$2,v.ordinality,i.id,(v.c->>'amount')::numeric,v.c->>'unit',(v.c->>'denominatorAmount')::numeric,v.c->>'denominatorUnit'
FROM jsonb_array_elements(sqlc.arg(items)::jsonb) WITH ORDINALITY v(c,ordinality) JOIN ingredients i ON i.code=v.c->>'ingredientCode';

-- name: AddPackLevel :exec
INSERT INTO sku_pack_levels(tenant_id,revision_id,ordinal,level,count,child,base_units_per_order_pack) VALUES($1,$2,$3,$4,$5,$6,$7);

-- name: RevokeIdentifiers :exec
UPDATE product_identifiers SET revoked_at=now() WHERE sku_id=$1 AND revoked_at IS NULL;

-- name: AddIdentifiers :exec
INSERT INTO product_identifiers(tenant_id,sku_id,source,kind,value,verified)
SELECT $1,$2,$3,v->>'kind',v->>'value',(v->>'verified')::bool FROM jsonb_array_elements(sqlc.arg(items)::jsonb) v;

-- name: SKUEvent :exec
INSERT INTO catalog_events(tenant_id,name,entity_id,version,sku_id,revision_id)
SELECT tenant_id,'catalog.sku.revised.v1',id,version,id,current_revision_id FROM product_skus WHERE product_skus.id=$1;

-- name: AliasEvent :exec
INSERT INTO catalog_events(tenant_id,name,entity_id,version,sku_id,revision_id)
SELECT a.tenant_id,'catalog.alias.changed.v1',a.id,a.version,a.sku_id,s.current_revision_id FROM product_aliases a JOIN product_skus s ON s.id=a.sku_id WHERE a.id=$1;

-- name: InvalidateAliases :many
UPDATE product_aliases SET status='STALE',version=version+1,updated_at=now()
WHERE sku_id=$1 AND status IN ('PROPOSED','VERIFIED') RETURNING id;

-- name: InvalidateMappings :exec
UPDATE supplier_sku_mappings SET status='REVOKED',version=version+1,updated_at=now()
WHERE sku_id=$1 AND status IN ('PROPOSED','VERIFIED');

-- name: ActiveSupplierExists :one
SELECT EXISTS(SELECT FROM suppliers WHERE id=$1 AND status='ACTIVE') AS active;

-- name: Aliases :many
SELECT (jsonb_strip_nulls(jsonb_build_object('id',id,'version',version,'skuId',sku_id,'supplierId',supplier_id,'rawAlias',raw_alias,'status',status,'identitySignature',identity_signature,'proposedBy',proposed_by)) || jsonb_build_object('verifiedBy',verified_by))::jsonb AS item FROM product_aliases
 WHERE id>sqlc.arg(after_id)::uuid AND (sqlc.arg(sku)::text='' OR sku_id::text=sqlc.arg(sku))
 ORDER BY id LIMIT sqlc.arg(page_size)::int;

-- name: Alias :one
SELECT (jsonb_strip_nulls(jsonb_build_object('id',id,'version',version,'skuId',sku_id,'supplierId',supplier_id,'rawAlias',raw_alias,'status',status,'identitySignature',identity_signature,'proposedBy',proposed_by)) || jsonb_build_object('verifiedBy',verified_by))::jsonb AS item FROM product_aliases WHERE id=$1;

-- name: ProposeAlias :one
INSERT INTO product_aliases(tenant_id,sku_id,supplier_id,raw_alias,normalized_alias,identity_signature,proposed_by,status)
 VALUES($1,$2,nullif(sqlc.arg(supplier)::text,'')::uuid,$3,$4,$5,$6,'PROPOSED') RETURNING id;

-- name: ChangeAlias :exec
UPDATE product_aliases SET status=sqlc.arg(state)::text,version=version+1,updated_at=now(),
 verified_by=CASE WHEN sqlc.arg(state)='VERIFIED' THEN sqlc.arg(actor)::uuid ELSE verified_by END WHERE id=$1;

-- name: IngredientList :many
SELECT jsonb_build_object('id',id,'version',version,'code',code,'name',canonical_name,'country',coalesce(country,''),'aliases',aliases)::jsonb AS item FROM ingredients WHERE id>sqlc.arg(after_id)::uuid ORDER BY id LIMIT sqlc.arg(page_size)::int;

-- name: AddIngredient :one
INSERT INTO ingredients(tenant_id,code,canonical_name,country,aliases,created_by) VALUES($1,$2,$3,nullif(sqlc.arg(country_name)::text,''),$4,$5)
 RETURNING jsonb_build_object('id',id,'version',version,'code',code,'name',canonical_name,'country',coalesce(country,''),'aliases',aliases)::jsonb AS item;

-- name: ManufacturerList :many
SELECT jsonb_build_object('id',id,'version',version,'code',code,'name',canonical_name,'country',coalesce(country,''),'aliases',aliases)::jsonb AS item FROM manufacturers WHERE id>sqlc.arg(after_id)::uuid ORDER BY id LIMIT sqlc.arg(page_size)::int;

-- name: AddManufacturer :one
INSERT INTO manufacturers(tenant_id,code,canonical_name,country,aliases,created_by) VALUES($1,$2,$3,nullif(sqlc.arg(country_name)::text,''),$4,$5)
 RETURNING jsonb_build_object('id',id,'version',version,'code',code,'name',canonical_name,'country',coalesce(country,''),'aliases',aliases)::jsonb AS item;
