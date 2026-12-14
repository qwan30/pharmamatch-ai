-- name: ListWarehouse :many
SELECT jsonb_build_object('id', id, 'version', version, 'code',code,'name',name,'location',location,'active',active)::jsonb AS item FROM warehouses
WHERE id > sqlc.arg(after_id)::uuid ORDER BY id LIMIT sqlc.arg(page_size)::int;

-- name: ListMember :many
SELECT jsonb_build_object('id', id, 'version', version, 'userId',user_id,'name',display_name,'roles',roles,'active',status='ACTIVE')::jsonb AS item FROM memberships
WHERE id > sqlc.arg(after_id)::uuid ORDER BY id LIMIT sqlc.arg(page_size)::int;

-- name: ListPolicy :many
SELECT jsonb_build_object('id', id, 'version', version, 'name',name,'threshold',threshold_vnd::text,'approvers',approvers,'active',active,'enabledAt',enabled_at)::jsonb AS item FROM approval_policies
WHERE id > sqlc.arg(after_id)::uuid ORDER BY id LIMIT sqlc.arg(page_size)::int;

-- name: ListAudit :many
SELECT jsonb_build_object('id', id, 'version', version, 'actorId',actor_id,'entityId',entity_id,'entity',
 CASE WHEN entity <> '' THEN entity
      WHEN action IN ('createSupplier','editSupplier') THEN 'suppliers'
      WHEN action IN ('createOffer','editOffer') THEN 'offers'
      WHEN action='compareOffers' THEN 'sku'
      ELSE entity END,
 'action',action,'reason',reason,'diff',diff,'requestId',request_id,'traceId',trace_id,'createdAt',created_at)::jsonb AS item FROM audit_events
WHERE (sqlc.arg(after_id)::uuid = '00000000-0000-0000-0000-000000000000'::uuid
   OR (created_at, id) < (SELECT prev.created_at, prev.id FROM audit_events prev WHERE prev.id = sqlc.arg(after_id)::uuid))
  AND (sqlc.arg(action_filter)::text = '' OR action = sqlc.arg(action_filter)::text)
  AND (sqlc.arg(search)::text = '' OR strpos(lower(concat_ws(' ', request_id, trace_id, entity, entity_id, actor_id)), lower(sqlc.arg(search)::text)) > 0)
ORDER BY created_at DESC, id DESC LIMIT sqlc.arg(page_size)::int;

-- name: Settings :one
SELECT jsonb_build_object('id', id, 'version', version, 'name',name,'timezone',timezone,'currency',currency,'demo',demo_mode,'language',language,'tokenLimit',token_limit,'concurrency',concurrency)::jsonb AS item FROM organizations WHERE id=$1;

-- name: CreateOrg :one
INSERT INTO organizations(id,tenant_id,name,slug) VALUES ($1,$1,$2,$3) RETURNING jsonb_build_object('id', id, 'version', version, 'name',name,'slug',slug)::jsonb AS item;

-- name: UpdateSettings :one
UPDATE organizations SET name=$1, timezone=$2, language=$3, token_limit=$4, concurrency=$5, version=version+1,updated_at=now()
 WHERE id=$6 AND version=$7 RETURNING jsonb_build_object('id', id, 'version', version, 'name',name,'timezone',timezone,'currency',currency,'demo',demo_mode,'language',language,'tokenLimit',token_limit,'concurrency',concurrency)::jsonb AS item;

-- name: AddWarehouse :one
INSERT INTO warehouses(tenant_id,code,name,location,active) VALUES ($1,$2,$3,$4,$5) RETURNING jsonb_build_object('id', id, 'version', version, 'code',code,'name',name,'location',location,'active',active)::jsonb AS item;

-- name: EditWarehouse :one
UPDATE warehouses SET code=$1,name=$2,location=$3,active=$4,updated_at=now(),version=version+1 WHERE id=$5 AND version=$6 RETURNING jsonb_build_object('id', id, 'version', version, 'code',code,'name',name,'location',location,'active',active)::jsonb AS item;

-- name: AddMember :one
INSERT INTO memberships(tenant_id,user_id,display_name,roles,status) VALUES ($1,$2,$3,$4,'ACTIVE') RETURNING jsonb_build_object('id', id, 'version', version, 'userId',user_id,'name',display_name,'roles',roles,'active',status='ACTIVE')::jsonb AS item;

-- name: EditMember :one
UPDATE memberships SET roles=$1,status=$2,version=version+1,updated_at=now() WHERE id=$3 AND version=$4 RETURNING jsonb_build_object('id', id, 'version', version, 'userId',user_id,'name',display_name,'roles',roles,'active',status='ACTIVE')::jsonb AS item;

-- name: AddPolicy :one
INSERT INTO approval_policies(tenant_id,name,threshold_vnd,approvers) VALUES ($1,$2,$3,$4) RETURNING jsonb_build_object('id', id, 'version', version, 'name',name,'threshold',threshold_vnd::text,'approvers',approvers,'active',active,'enabledAt',enabled_at)::jsonb AS item;

-- name: DisablePolicies :exec
UPDATE approval_policies SET active=false,version=version+1,updated_at=now() WHERE active;

-- name: ActivatePolicy :one
UPDATE approval_policies SET active=true,enabled_at=now(),version=version+1,updated_at=now() WHERE id=$1 AND version=$2 AND enabled_at IS NULL RETURNING jsonb_build_object('id', id, 'version', version, 'name',name,'threshold',threshold_vnd::text,'approvers',approvers,'active',active,'enabledAt',enabled_at)::jsonb AS item;

-- name: Record :exec
INSERT INTO audit_events(tenant_id,actor_id,action,entity,entity_id,version,reason,diff,request_id,trace_id) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10);

-- name: LockKey :exec
SELECT pg_advisory_xact_lock(hashtextextended($1::text,0));

-- name: ForgetExpired :exec
DELETE FROM idempotency_keys WHERE tenant_id=$1 AND actor_id=$2 AND route=$3 AND key=$4 AND expires_at<=now();

-- name: Recall :one
SELECT request_hash,response,status FROM idempotency_keys WHERE tenant_id=$1 AND actor_id=$2 AND route=$3 AND key=$4;

-- name: Remember :exec
INSERT INTO idempotency_keys(tenant_id,actor_id,route,key,request_hash,response,status) VALUES($1,$2,$3,$4,$5,$6,$7);

-- name: CheckMember :one
SELECT m.id,m.status,m.roles FROM memberships m JOIN organizations o ON o.id=m.tenant_id WHERE m.user_id=$1 AND o.status='ACTIVE' FOR SHARE OF m;

-- name: OrgLock :one
SELECT version FROM organizations WHERE id=$1 FOR UPDATE;

-- name: WarehouseVersion :one
SELECT version FROM warehouses WHERE id=$1 FOR UPDATE;

-- name: MemberVersion :one
SELECT version,user_id FROM memberships WHERE id=$1 FOR UPDATE;

-- name: PolicyVersion :one
SELECT version,enabled_at IS NOT NULL AS used FROM approval_policies WHERE id=$1 FOR UPDATE;

-- name: CountAdmins :one
SELECT count(*) FROM memberships WHERE status='ACTIVE' AND 'Admin'=ANY(roles);
