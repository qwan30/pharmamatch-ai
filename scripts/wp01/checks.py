import json
import os
import subprocess
import tempfile
from pathlib import Path

from stack import AI, CORE, OUT, PNPM, PYTHON, ROOT, SKILL, WEB, revision, run
from toolchain import tool

GUARDS = ROOT / "tools/architecture-lint"
GO = ["go", "run", GUARDS / "go_boundaries.go"]
PY = [PYTHON, GUARDS / "py_ast_guard.py"]
DDL = [PYTHON, GUARDS / "rls_ddl_lint.py"]
JS = ["node", GUARDS / "web_token_guard.mjs"]


def negative_tests():
    seen = []
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)

        def reject(command, *reasons):
            proc = subprocess.run(
                [*command, root], cwd=ROOT, capture_output=True, text=True, check=False
            )
            output = proc.stdout + proc.stderr
            if not proc.returncode or any(tag not in output for tag in reasons):
                raise RuntimeError((reasons, output))
            seen.extend(reasons)

        def write(name, content):
            f = root / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(content, encoding="utf8")

        write(
            "internal/purchase/domain/bad.go",
            """package domain
import ("net/http"; pool "github.com/jackc/pgx/v5/pgxpool"; tx "github.com/jackc/pgx/v5")
func bad(p *pool.Pool,t tx.Tx) float64 {p.Exec(ctx,fmt.Sprintf("SELECT %s",s));return 0}""",
        )
        write(
            "cmd/api/handler.go",
            'package main\nimport "pharmamatch/core/internal/platform/db/queries"',
        )
        reject(
            GO,
            "raw-pool",
            "raw-transaction",
            "floating-money",
            "domain-http",
            "handler-queries",
            "dynamic-sql",
        )
        write(
            "bad.py",
            """from sqlalchemy.engine import Engine
import pickle as p
from subprocess import run
from openpyxl import load_workbook
from pydantic import BaseModel as Model
class Request(Model): pass
p.loads(data)
run("hello",shell=True)
load_workbook("unsafe.xlsx",read_only=True)""",
        )
        reject(
            PY,
            "business-db",
            "unsafe-execution",
            "unsafe-shell",
            "unsafe-workbook",
            "extra-fields",
        )
        write(
            "bad.sql",
            "CREATE TABLE audit_events(id uuid, x uuid REFERENCES warehouses(id), quantity int);",
        )
        reject(
            DDL,
            "tenant-id",
            "tenant-unique",
            "composite-fk",
            "enable-rls",
            "force-rls",
            "read-write-policy",
            "append-only",
            "invalid-range",
        )
        sql = (ROOT / "db/migrations/0001_foundation.sql").read_text()
        write("bad.sql", sql.replace("WITH CHECK (tenant_id =", "WITH CHECK (other ="))
        reject(DDL, "read-write-policy")
        quoted = sql.replace("CREATE TABLE warehouses", 'CREATE TABLE "warehouses"')
        write(
            "bad.sql",
            quoted.replace("ALTER TABLE warehouses FORCE ROW LEVEL SECURITY;", ""),
        )
        reject(DDL, "force-rls")
        write(
            "bad.sql",
            sql.replace(
                "-- +goose Down",
                "CREATE TABLE custom.insufficient (id uuid);\n-- +goose Down",
            ),
        )
        reject(DDL, "unparsed-table")
        write(
            "bad.sql",
            "ALTER TABLE warehouses ADD CONSTRAINT unsafe FOREIGN KEY(id) REFERENCES memberships(id);",
        )
        reject(DDL, "composite-fk")
        write(
            "bad.sql",
            "ALTER TABLE warehouses ADD FOREIGN KEY(id) REFERENCES memberships(id);",
        )
        reject(DDL, "composite-fk")
        write("styles/tokens.css", (WEB / "styles/tokens.css").read_text())
        for source, reason in [
            ('useQuery({queryKey:["warehouse"]})', "unscoped-query"),
            ("queryOptions(options)", "unscoped-query"),
            (
                'import { useQuery as read } from "@tanstack/react-query"; read({queryKey:["x"]})',
                "unscoped-query",
            ),
            ('useQuery({queryKey:tenantQueryKey("", "workspace")})', "missing-tenant"),
            ("process.env.NEXT_PUBLIC_ADMIN_TOKEN", "public-secret"),
            ('const red="#f00"', "raw-color"),
        ]:
            write("components/test.tsx", source)
            reject(JS, reason)
    return seen


def lint_all():
    passed = []

    def check(name, *command, cwd=ROOT, env=None):
        output = run(*command, cwd=cwd, env=env)
        if name == "gofmt" and output.strip():
            raise RuntimeError(output)
        passed.append(name)

    check("go-ast", *GO, CORE)
    check("python-ast", *PY, AI / "app", AI / "pharmamatch")
    check("rls", *DDL, ROOT / "db/migrations")
    fixtures = negative_tests()
    check("gofmt", "gofmt", "-s", "-l", ".", cwd=CORE)
    check("vet", "go", "vet", "./...", cwd=CORE)
    check("golangci", tool("golangci-lint"), "run", "./...", cwd=CORE)
    for c in ["compile", "diff"]:
        check("sqlc-" + c, tool("sqlc"), c, cwd=CORE)
    for c in ["ruff check .", "ruff format --check .", "pyright"]:
        check(c, "uv", "run", "--frozen", *c.split(), cwd=AI)
    web_env = dict(os.environ)
    opts = web_env.get("NODE_OPTIONS", "").strip()
    if "--max-old-space-size=" not in opts:
        web_env["NODE_OPTIONS"] = (opts + " --max-old-space-size=2048").strip()
    for c in ["lint", "typecheck"]:
        check(c, *PNPM, *c.split(), cwd=WEB, env=web_env)
    check("foundation-indexing", "node", GUARDS / "web_index_guard.mjs", cwd=WEB)
    check(
        "verification-types",
        *PNPM,
        "exec",
        "tsc",
        "--noEmit",
        "--skipLibCheck",
        "--target",
        "es2022",
        "--module",
        "nodenext",
        "--allowJs",
        "--strict",
        "--allowImportingTsExtensions",
        "scripts/verify.ts",
        "scripts/journey.ts",
        "scripts/catalog.ts",
        "scripts/documents.ts",
        "scripts/review.ts",
        "scripts/procurement.ts",
        "scripts/buyer-sourcing.ts",
        "scripts/receiving.ts",
        "scripts/invoicing.ts",
        "scripts/copilot.ts",
        "scripts/p3-impact.ts",
        "scripts/weekly.ts",
        "scripts/portal-pilot.ts",
        cwd=ROOT / SKILL,
    )
    (OUT / "lint-summary.json").write_text(
        json.dumps(
            {"revision": revision(), "passed": passed, "negative": fixtures}, indent=2
        )
    )
    print(len(passed), "checks and", len(fixtures), "rejected violations")
