import re
import sys
from pathlib import Path


def violations(source):
    source = re.sub(r"--[^\n]*|/\*.*?\*/", "", source, flags=re.DOTALL)
    source = re.sub(r'"([a-z_][a-z_0-9]*)"', r"\1", source)
    sql = re.sub(r"\s+", "", source.lower())
    boundary = (
        "(tenant_id=nullif(current_setting('app.current_tenant_id',true),'')::uuid)"
    )
    tables = re.findall(r"createtable([a-z_0-9]+)\(([^;]*?)\);", sql)
    if len(tables) != sql.count("createtable"):
        yield "unknown", "unparsed-table"
    for table, body in tables:
        if table == "users":
            continue
        required = {
            "tenant-id": "tenant_iduuidnotnull" in body,
            "tenant-unique": "unique(tenant_id,id)" in body,
            "enable-rls": f"altertable{table}enablerowlevelsecurity;" in sql,
            "force-rls": f"altertable{table}forcerowlevelsecurity;" in sql,
            "read-write-policy": f"createpolicytenant_boundaryon{table}topharmamatch_appusing{boundary}withcheck{boundary};"
            in sql,
        }
        if table in {"audit_events", "stock_movements"}:
            required["append-only"] = (
                f"beforeupdateordeleteortruncateon{table}" in sql
                and not re.search(
                    rf"grant[^;]*(update|delete|truncate|all)[^;]*on{table}to", sql
                )
            )
        for name, ok in required.items():
            if not ok:
                yield table, name
        for fk in re.finditer(r"references(\w+)\(([^)]+)\)", body):
            target, fields = fk.groups()
            if target == "users":
                continue
            prefix = body[: fk.start()]
            if (
                target == "organizations"
                and prefix.endswith("tenant_iduuidnotnull")
                and fields == "id"
            ):
                continue
            if not fields.startswith("tenant_id,") or not re.search(
                r"foreignkey\(tenant_id,\w+\)$", prefix
            ):
                yield table, "composite-fk"
        for field in re.findall(
            r"(?:^|,)(\w*(?:_vnd|quantity|stock))(?:(?:big|small)?int(?:eger)?|numeric)",
            body,
        ):
            if f"check({field}>0)" not in body and (
                "quantity" in field or f"check({field}>=0)" not in body
            ):
                yield table, "invalid-range"


if __name__ == "__main__":
    failed = False
    for path in Path(sys.argv[1]).glob("*.sql"):
        for table, reason in violations(
            path.read_text(encoding="utf8").split("-- +goose Down")[0]
        ):
            print(f"{path}:{table} {reason}")
            failed = True
    sys.exit(int(failed))
