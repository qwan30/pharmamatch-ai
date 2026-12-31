import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from stack import (
    AI,
    CORE,
    GO_IMAGE,
    OUT,
    PNPM,
    PYTHON,
    ROOT,
    SKILL,
    WEB,
    revision,
    run,
)
from toolchain import tool

GUARDS = ROOT / "tools/architecture-lint"
GO = ["go", "run", GUARDS / "go_boundaries.go"]
PY = [PYTHON, GUARDS / "py_ast_guard.py"]
DDL = [PYTHON, GUARDS / "rls_ddl_lint.py"]
JS = ["node", GUARDS / "web_token_guard.mjs"]


def _binary(name):
    found = shutil.which(name)
    if found:
        return found
    roots = []
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        roots.append(Path(local_app_data) / "Codex/brain/pharmamatch-wp01/go/bin")
    roots.append(ROOT / ".local/go/bin")
    for root in roots:
        candidate = root / (name + ".exe" if os.name == "nt" else name)
        if candidate.exists():
            return str(candidate)
    return None


def _container_path(path):
    value = Path(path)
    try:
        return "/src/" + value.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return str(path)


def _go_env():
    env = dict(os.environ)
    binary = _binary("go")
    if binary:
        directory = str(Path(binary).parent)
        env["PATH"] = directory + os.pathsep + env.get("PATH", "")
    return env


def _go_command(binary, *args, cwd=ROOT):
    local_binary = _binary(binary)
    if local_binary:
        return [local_binary, *args]
    if not shutil.which("docker"):
        raise RuntimeError(f"{binary} is unavailable and Docker is not installed")
    container_cwd = "/src"
    try:
        container_cwd += "/" + Path(cwd).resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        raise RuntimeError("Go fallback cwd must be inside the repository")
    converted = [_container_path(arg) if isinstance(arg, Path) else arg for arg in args]
    return [
        "docker",
        "run",
        "--rm",
        "--mount",
        f"type=bind,source={ROOT},target=/src",
        "--workdir",
        container_cwd,
        GO_IMAGE,
        binary,
        *converted,
    ]


def _go_guard_command(target):
    return _go_command("go", "run", GUARDS / "go_boundaries.go", target)


def negative_tests():
    seen = []
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".lint-fixture-") as td:
        root = Path(td)

        def reject(command, *reasons, append_root=True):
            args = [*command, root] if append_root else list(command)
            proc = subprocess.run(
                args, cwd=ROOT, capture_output=True, text=True, check=False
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
            _go_guard_command(root),
            "raw-pool",
            "raw-transaction",
            "floating-money",
            "domain-http",
            "handler-queries",
            "dynamic-sql",
            append_root=False,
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

    go_env = _go_env()
    check("go-ast", *_go_guard_command(CORE), cwd=ROOT, env=go_env)
    check("python-ast", *PY, AI / "app", AI / "pharmamatch")
    check("rls", *DDL, ROOT / "db/migrations")
    fixtures = negative_tests()
    check(
        "gofmt",
        *_go_command("gofmt", "-s", "-l", ".", cwd=CORE),
        cwd=CORE,
        env=go_env,
    )
    check(
        "vet", *_go_command("go", "vet", "./...", cwd=CORE), cwd=CORE, env=go_env
    )
    check("golangci", tool("golangci-lint"), "run", "./...", cwd=CORE, env=go_env)
    for c in ["compile", "diff"]:
        check("sqlc-" + c, tool("sqlc"), c, cwd=CORE, env=go_env)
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
