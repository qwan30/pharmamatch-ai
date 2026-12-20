import json
import os
import platform
import subprocess
import sys
import time
from urllib.request import urlopen

from local import OUT, ROOT, compose, configure, realm

SKILL = ".agents/skills/verify-pharmamatch"
PNPM = ["corepack.cmd" if os.name == "nt" else "corepack", "pnpm@9.15.9"]
PYTHON = sys.executable
CORE = ROOT / "services/core"
AI = ROOT / "services/ai"
WEB = ROOT / "apps/web"


def run(*args, cwd=ROOT, log=None, env=None):
    print("+", *map(str, args), flush=True)
    result = subprocess.run(
        args,
        check=False,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf8",
        errors="replace",
    )
    output = result.stdout
    for key in (
        "PM_DB_PASSWORD",
        "PM_APP_PASSWORD",
        "PM_USER_PASSWORD",
        "PM_MINIO_PASSWORD",
        "PM_WORKLOAD_KEY",
        "PM_CURSOR_KEY",
    ):
        if os.getenv(key):
            output = output.replace(os.environ[key], "[redacted]")
    if log:
        (OUT / log).write_text(output, encoding="utf8")
    print(output[-2200:], flush=True)
    if result.returncode:
        raise SystemExit(result.returncode)
    return output


def generate():
    run(PYTHON, "scripts/wp01/generate.py")
    from toolchain import tool

    run(tool("sqlc"), "generate", cwd=CORE)


def bootstrap():
    realm()
    run("docker", "compose", "version")
    run("go", "version")
    run("go", "mod", "download", cwd=CORE)
    run("uv", "sync", "--frozen", "--dev", cwd=AI)
    for directory in [WEB, ROOT / SKILL]:
        run(*PNPM, "install", "--frozen-lockfile", cwd=directory)
    run(*PNPM, "exec", "playwright", "install", "chromium", cwd=ROOT / SKILL)
    generate()


def up():
    realm()
    compose("up", "--build", "-d", "--wait", "--wait-timeout", "300")
    health(False)


def health(ready=True):
    raw = compose("ps", "--format", "json", capture_output=True, text=True).stdout
    services = [json.loads(line) for line in raw.splitlines() if line.strip()]
    names = {
        "postgres",
        "cache",
        "broker",
        "keycloak",
        "ai",
        "worker-scan",
        "worker-extract",
        "worker-match",
        "web",
        "core",
        "dispatcher",
        "qdrant",
        "minio",
    }
    checks = {s["Service"]: s["Health"] for s in services}
    if set(checks) != names or set(checks.values()) != {"healthy"}:
        raise RuntimeError(checks)
    for port, path in [
        (8181, "/health/ready" if ready else "/health/live"),
        (8182, "/health/ready"),
        (3180, "/login"),
        (8180, "/realms/pharmamatch/.well-known/openid-configuration"),
    ]:
        with urlopen(f"http://127.0.0.1:{port}{path}", timeout=10) as r:
            assert r.status == 200
    for role in ("cache", "broker"):
        assert (
            compose(
                "exec", "-T", role, "redis-cli", "ping", capture_output=True
            ).stdout.strip()
            == b"PONG"
        )
    ids = [
        compose("exec", "-T", role, "redis-cli", "info", "server", capture_output=True)
        .stdout.split(b"run_id:")[1]
        .split()[0]
        for role in ("cache", "broker")
    ]
    assert ids[0] != ids[1]
    compose(
        "exec",
        "-T",
        "minio",
        "sh",
        "-ec",
        'mc alias set local http://127.0.0.1:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null && mc stat local/pharmamatch >/dev/null',
    )
    report = {
        "revision": revision(),
        "services": checks,
        "readiness": ready,
        "distinctRedis": True,
        "bucket": "pharmamatch",
        "platform": platform.platform(),
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    (OUT / "compose-health.json").write_text(
        json.dumps(report, indent=2), encoding="utf8"
    )
    print(len(names), "services healthy. Core readiness tested:", ready)


def revision():
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()


def migrate():
    run("go", "run", "./cmd/migrate", cwd=CORE, log="migration-last.log")
    health()


def seed():
    run("go", "run", "./cmd/seed", cwd=CORE, log="seed.log")


def recovery():
    probe = "wp01_disposable"
    cmd = ["exec", "-T", "postgres"]
    compose(*cmd, "createdb", "-U", "postgres", probe)
    try:
        env = dict(
            os.environ,
            MIGRATION_URL=os.environ["MIGRATION_URL"].replace(
                "/pharmamatch?", "/" + probe + "?"
            ),
        )
        run(
            "go",
            "run",
            "./cmd/migrate",
            "recovery",
            cwd=CORE,
            env=env,
            log="migration-recovery.log",
        )
        count = compose(
            *cmd,
            "psql",
            "-U",
            "postgres",
            "-d",
            probe,
            "-Atc",
            "SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relrowsecurity AND relforcerowsecurity",
            capture_output=True,
        )
        assert count.stdout.strip() == b"75", count.stdout.strip()
        print("75 FORCE RLS tables verified after disposable migration recovery")
    finally:
        compose(*cmd, "dropdb", "-U", "postgres", probe)


def foundation():
    health()
    run(
        "go",
        "test",
        "-v",
        "-count=1",
        "./internal/platform/db",
        "./internal/platform/telemetry",
        cwd=CORE,
        log="rls-pgx-pool-reuse-01010.log",
    )
    run(PYTHON, "scripts/wp01/api_test.py", "isolation", log="revocation-wp01-test.log")
    run(
        PYTHON,
        "scripts/wp01/api_test.py",
        "concurrency",
        log="idempotency-conflict-test.log",
    )
    run(
        "uv",
        "run",
        "--frozen",
        "--project",
        "services/ai",
        "python",
        "scripts/wp01/validate_live.py",
        log="response-validation.log",
    )


def catalog():
    health()
    run(
        "go",
        "test",
        "-count=1",
        "-v",
        "./internal/catalog/...",
        "./internal/platform/identity/...",
        "./internal/supplier/...",
        cwd=CORE,
        log="catalog-integration.log",
    )
    run(PYTHON, "scripts/wp01/catalog_api.py")
    run(
        "uv",
        "run",
        "--frozen",
        "--project",
        "services/ai",
        "python",
        "scripts/wp01/validate_live.py",
        "wp02",
        log="wp02-validation.log",
    )


def integration():
    foundation()
    catalog()
    wp04_test = ROOT / "tests/integration/test_wp04_extraction.py"
    if wp04_test.exists():
        run(
            "uv",
            "run",
            "--frozen",
            "--project",
            "services/ai",
            "pytest",
            "-v",
            str(wp04_test),
            log="wp04-integration.log",
        )
    wp05_test = ROOT / "tests/integration/test_wp05_matching.py"
    if wp05_test.exists():
        run(
            "uv",
            "run",
            "--frozen",
            "--project",
            "services/ai",
            "pytest",
            "-v",
            str(wp05_test),
            log="wp05-integration.log",
        )
    wp06_test = ROOT / "tests/integration/test_wp06_review.py"
    if wp06_test.exists():
        run(
            "uv",
            "run",
            "--frozen",
            "--project",
            "services/ai",
            "pytest",
            "-v",
            str(wp06_test),
            "tests/integration/test_p0_reliability.py",
            log="wp06-integration.log",
        )
    wp07_test = ROOT / "tests/integration/test_wp07_procurement.py"
    if wp07_test.exists():
        run(
            "uv",
            "run",
            "--frozen",
            "--project",
            "services/ai",
            "pytest",
            "-v",
            str(wp07_test),
            "tests/integration/test_budget_sourcing.py",
            log="wp07-integration.log",
        )
    wp08_test = ROOT / "tests/integration/test_wp08_receiving_inventory_invoicing.py"
    if wp08_test.exists():
        run(
            "uv",
            "run",
            "--frozen",
            "--project",
            "services/ai",
            "pytest",
            "-v",
            str(wp08_test),
            log="wp08-integration.log",
        )
    run(
        "uv",
        "run",
        "--frozen",
        "--project",
        "services/ai",
        "pytest",
        "-v",
        "tests/integration/test_wp09_copilot.py",
        "tests/integration/test_wp10_exports.py",
        "tests/integration/test_wp11_evaluations.py",
        "tests/integration/test_p1_trace.py",
        "tests/integration/test_p1_retry.py",
        "tests/integration/test_p3_impact.py",
        "tests/integration/test_portal_pilot.py",
        "tests/integration/test_procurement_step3_copilot.py::test_step3_research_disabled_default_and_wp09_intact",
        log="wp09-wp11-integration.log",
    )


def security():
    run(PYTHON, "scripts/wp01/api_test.py", "security", log="workload.log")
    run(
        "uv",
        "run",
        "--frozen",
        "--project",
        "services/ai",
        "python",
        "scripts/wp01/validate_live.py",
        "security",
        log="health-contracts.log",
    )
    run(
        "go",
        "test",
        "-count=1",
        "-v",
        "./internal/platform/db",
        cwd=CORE,
        log="security-db.log",
    )
    run(
        "uv",
        "run",
        "--frozen",
        "--project",
        "services/ai",
        "python",
        "-m",
        "pytest",
        "-v",
        "tests/security",
        log="security-scenarios.log",
    )


def faults():
    args = [
        "uv",
        "run",
        "--frozen",
        "--project",
        "services/ai",
        "pytest",
        "-v",
        "tests/fault-injection",
    ]
    filt = os.getenv("TEST_FILTER", "").strip()
    if filt:
        args.extend(["-k", filt])
    run(*args, log="fault-injection.log")


def tests():
    unit = dict(os.environ)
    unit.pop("INTEGRATION_URL", None)
    run(
        "go",
        "test",
        "-race",
        "-p=2",
        "-count=1",
        "./...",
        cwd=CORE,
        env=unit,
        log="go-unit.log",
    )
    run("uv", "run", "--frozen", "pytest", "-q", cwd=AI, log="ai-unit.log")
    run(*PNPM, "test", cwd=WEB, log="web-unit.log")
    run("node", "--test", SKILL + "/scripts/scope.test.mjs")
    run(PYTHON, "scripts/ci/test_foundation.py")
    run(PYTHON, "scripts/ci/test_checkout.py")


def contract():
    run(
        "uv",
        "run",
        "--project",
        "services/ai",
        "--frozen",
        "python",
        "scripts/wp01/test_contract.py",
        log="contract.log",
    )
    run(
        "go", "test", "-count=1", "-run", "^TestProblemEnvelope$", "./cmd/api", cwd=CORE
    )
    run("go", "test", "./...", cwd=ROOT / "contracts/generated/go")
    run(
        *PNPM,
        "exec",
        "tsc",
        "--noEmit",
        "--skipLibCheck",
        "--strict",
        "--target",
        "es2022",
        "../../contracts/generated/typescript/core.ts",
        "../../contracts/generated/typescript/ai.ts",
        "../../contracts/generated/typescript/internal.ts",
        cwd=WEB,
    )


def lint():
    from checks import lint_all

    lint_all()


if __name__ == "__main__":
    os.chdir(ROOT)
    command = sys.argv[1]
    if command in {
        "up",
        "migrate",
        "seed",
        "down",
        "test-integration",
        "test-foundation",
        "test-catalog",
        "test-security",
        "test-faults",
        "recovery",
        "health",
    }:
        configure()
    {
        "bootstrap": bootstrap,
        "generate": generate,
        "up": up,
        "down": lambda: compose("down"),
        "migrate": migrate,
        "seed": seed,
        "lint": lint,
        "test": tests,
        "test-contract": contract,
        "test-integration": integration,
        "test-foundation": foundation,
        "test-catalog": catalog,
        "test-security": security,
        "test-faults": faults,
        "test-e2e": lambda: run(
            *PNPM, "--dir", SKILL, "verify", "--enabled", log="browser-journeys.log"
        ),
        "recovery": recovery,
        "health": health,
    }[command]()
