import json
import re
import sys
from urllib.request import urlopen

from jsonschema import Draft202012Validator
from local import OUT, ROOT


def contract(service):
    return json.loads(
        (ROOT / "contracts/openapi" / (service + ".yaml")).read_text(encoding="utf8")
    )


def validate(doc, path, verb, status, body):
    op = doc["paths"][path][verb]
    response = op["responses"][str(status) if status < 400 else "default"]
    schema = next(iter(response["content"].values()))["schema"]
    validator = Draft202012Validator(
        {**schema, "components": doc["components"]},
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
    validator.validate(body)
    return op["operationId"]


if sys.argv[1:] == ["security"]:
    for service, port in [("ai", 8182), ("core", 8181)]:
        doc = contract(service)
        prefix = doc["servers"][0]["url"].rstrip("/")
        for path in ["/health/live", "/health/ready"]:
            with urlopen(
                f"http://127.0.0.1:{port}{prefix}{path}", timeout=8
            ) as response:
                validate(doc, path, "get", response.status, json.load(response))
    for record in json.loads((OUT / "security.json").read_text(encoding="utf8")):
        service = "internal" if record["path"].startswith("/internal/") else "core"
        doc = contract(service)
        path = record["path"].removeprefix(doc["servers"][0]["url"])
        validate(doc, path, "get", record["status"], record["body"])
    print(
        "Core, AI and workload health routes and authorization failures match all three contracts"
    )
    sys.exit(0)

doc = contract("core")
covered = set()
wp02 = sys.argv[1:] == ["wp02"]
samples = (
    [ROOT / "artifacts/wp02/api-response.json"]
    if wp02
    else [OUT / "isolation.json", OUT / "concurrency.json"]
)
for filename in samples:
    for record in json.loads(filename.read_text(encoding="utf8")):
        path = record["path"].removeprefix("/api/v1")
        template = next(
            k
            for k in doc["paths"]
            if re.fullmatch(
                k.replace("{id}", "[0-9a-f-]{36}")
                .replace("{revision}", "[0-9]+")
                .replace("{mappingId}", "[0-9a-f-]{36}"),
                path,
            )
        )
        verb = record["method"].lower()
        operation = validate(doc, template, verb, record["status"], record["body"])
        if record["status"] < 400:
            covered.add(operation)
expected = {
    op["operationId"]
    for path, routes in doc["paths"].items()
    if not path.startswith("/health/")
    for op in routes.values()
    if (
        op.get("x-work-package") == "WP02"
        if wp02
        else op.get("x-work-package") in (None, "WP01")
    )
}
assert covered == expected, expected - covered
print(len(covered), "authenticated Core operations returned matching envelopes")
