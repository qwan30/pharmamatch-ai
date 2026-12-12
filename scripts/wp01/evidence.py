import json
import sys

from local import compose, configure

SQL = """
SELECT json_build_object(
 'checked_at', clock_timestamp(),
 'warehouses', (SELECT json_agg(json_build_object('id',id,'tenant',tenant_id,'name',name,'version',version) ORDER BY id)
    FROM warehouses WHERE tenant_id IN ('11111111-1111-4111-8111-111111111111','22222222-2222-4222-8222-222222222222')),
 'manager', (SELECT status FROM memberships WHERE user_id='10000000-0000-4000-8000-000000000002' AND tenant_id='11111111-1111-4111-8111-111111111111'),
 'events', (SELECT json_agg(e ORDER BY created_at) FROM (SELECT action,actor_id,entity_id,version,request_id,trace_id,created_at
    FROM audit_events WHERE tenant_id='11111111-1111-4111-8111-111111111111' ORDER BY created_at DESC LIMIT 15) e),
 'restricted_tables', (SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relrowsecurity AND relforcerowsecurity)
);
"""


def snapshot():
    command = compose(
        "exec",
        "-T",
        "postgres",
        "psql",
        "-U",
        "postgres",
        "-d",
        "pharmamatch",
        "-v",
        "ON_ERROR_STOP=1",
        "-Atc",
        SQL,
        capture_output=True,
    )
    return json.loads(command.stdout)


def restore():
    from api_test import USERS, A, request, token

    actor = token("admin")
    manager = next(
        m
        for m in request(actor, "GET", "/members", A)["data"]
        if m["userId"] == USERS["manager"]
    )
    if not manager["active"]:
        request(
            actor,
            "PATCH",
            "/members/" + manager["id"],
            A,
            {"active": True, "roles": manager["roles"]},
            manager["version"],
        )


if __name__ == "__main__":
    configure()
    if "restore" in sys.argv:
        restore()
    print(json.dumps(snapshot()))
