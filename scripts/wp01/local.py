import json
import os
import secrets
from pathlib import Path
from subprocess import run

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "artifacts/wp01"
OUT.mkdir(parents=True, exist_ok=True)
ENV = ROOT / ".env.wp01"
USERS = {
    "buyer": "10000000-0000-4000-8000-000000000001",
    "manager": "10000000-0000-4000-8000-000000000002",
    "admin": "10000000-0000-4000-8000-000000000003",
    "south": "10000000-0000-4000-8000-000000000004",
    "portal1": "10000000-0000-4000-8000-000000000006",
    "portal2": "10000000-0000-4000-8000-000000000007",
    "invite": "10000000-0000-4000-8000-000000000005",
}


def env(base=None):
    target = os.environ if base is None else dict(base)
    entries = []
    for key in ("NO_PROXY", "no_proxy"):
        for item in target.get(key, "").split(","):
            item = item.strip()
            if item and item not in entries:
                entries.append(item)
    for host in ("127.0.0.1", "localhost"):
        if host not in entries:
            entries.append(host)
    merged = ",".join(entries)
    target["NO_PROXY"] = merged
    target["no_proxy"] = merged
    return target


env()


def configure():
    env()
    defaults = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    if not ENV.exists():
        with ENV.open("x", encoding="utf-8", newline="\n") as f:
            for entry in defaults:
                f.write(
                    entry
                    + (secrets.token_hex(32) if entry.endswith("=") else "")
                    + "\n"
                )
    values = dict(
        line.split("=", 1) for line in ENV.read_text().splitlines() if "=" in line
    )
    for entry in defaults:
        key, expected = entry.split("=", 1)
        if (expected and values.get(key) != expected) or (
            not expected and len(values.get(key, "")) < 32
        ):
            raise ValueError("Check local WP01 configuration for " + key)
    os.environ.update(values)
    port = int(os.environ.get("PM_POSTGRES_PORT", "55431"))
    if not 1 <= port <= 65535:
        raise ValueError("Invalid PM_POSTGRES_PORT")
    for user, key, name in [
        ("postgres", "PM_DB_PASSWORD", "MIGRATION_URL"),
        ("pharmamatch_login", "PM_APP_PASSWORD", "INTEGRATION_URL"),
    ]:
        os.environ[name] = (
            f"postgresql://{user}:{values[key]}@127.0.0.1:{port}/pharmamatch?sslmode=disable"
        )
    env()
    return values


def realm():
    values = configure()
    web = values["PHARMAMATCH_ORIGIN"]
    client = {
        "clientId": "pm-web",
        "publicClient": True,
        "enabled": True,
        "protocol": "openid-connect",
        "standardFlowEnabled": True,
        "directAccessGrantsEnabled": False,
        "redirectUris": [web + "/api/auth/callback"],
        "attributes": {"pkce.code.challenge.method": "S256"},
    }
    probe = {
        "clientId": "pm-integration",
        "publicClient": True,
        "enabled": True,
        "standardFlowEnabled": False,
        "directAccessGrantsEnabled": True,
        "protocol": "openid-connect",
    }
    for config in (client, probe):
        config["protocolMappers"] = [
            {
                "name": "core",
                "protocol": "openid-connect",
                "protocolMapper": "oidc-audience-mapper",
                "config": {
                    "included.custom.audience": "pm-core",
                    "access.token.claim": "true",
                    "id.token.claim": "false",
                },
            }
        ]
    data = {
        "realm": "pharmamatch",
        "enabled": True,
        "sslRequired": "none",
        "registrationAllowed": False,
        "accessTokenLifespan": 300,
        "clients": [client, probe],
        "users": [
            {
                "id": uid,
                "username": name,
                "email": name + "@example.invalid",
                "emailVerified": True,
                "enabled": True,
                "firstName": name.title(),
                "lastName": "Synthetic",
                "credentials": [
                    {
                        "type": "password",
                        "temporary": False,
                        "value": values["PM_USER_PASSWORD"],
                    }
                ],
            }
            for name, uid in USERS.items()
        ],
    }
    folder = ROOT / ".local/wp01"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "pharmamatch-realm.json").write_text(json.dumps(data), encoding="utf-8")


def compose(*args, **options):
    project = os.environ.get("PM_COMPOSE_PROJECT", "pmwp01")
    return run(
        ["docker", "compose", "-p", project, "--env-file", str(ENV), *args],
        cwd=ROOT,
        check=True,
        **options,
    )


if __name__ == "__main__":
    realm()
