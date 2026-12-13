import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator
from openapi_spec_validator import validate

root = Path(__file__).resolve().parents[2]
operations = {
    "/me": "get",
    "/organizations": "get post",
    "/organizations/{id}/select": "post",
    "/organization/settings": "get patch",
    "/members": "get post",
    "/members/{id}": "patch",
    "/warehouses": "get post",
    "/warehouses/{id}": "patch",
    "/approval-policies": "get post",
    "/approval-policies/{id}/activate": "post",
    "/audit-events": "get",
    "/health/live": "get",
    "/health/ready": "get",
    "/catalog/skus": "get post",
    "/catalog/skus/{id}": "get patch",
    "/catalog/ingredients": "get post",
    "/catalog/manufacturers": "get post",
    "/catalog/aliases": "get post",
    "/suppliers": "get post",
    "/suppliers/{id}": "get patch",
    "/offers": "get post",
    "/offers/{id}": "get patch",
    "/suppliers/{id}/mappings": "get post",
    "/catalog/search": "get",
    "/catalog/skus/{id}/revisions": "get",
    "/catalog/skus/{id}/revisions/{revision}": "get",
    "/catalog/skus/{id}/archive": "post",
    "/catalog/aliases/{id}/approve": "post",
    "/catalog/aliases/{id}/revoke": "post",
    "/catalog/imports": "post",
    "/catalog/imports/{id}": "get",
    "/catalog/exports": "post",
    "/catalog/exports/{id}": "get",
    "/catalog/imports/{id}/finalize": "post",
    "/catalog/imports/{id}/commit": "post",
    "/suppliers/{id}/mappings/{mappingId}/verify": "post",
    "/offers/compare": "post",
}


class ContractTests(unittest.TestCase):
    def test_shared_problem(self):
        vector = json.loads((root / "contracts/tests/forbidden.json").read_text())
        for service in ("core", "internal", "ai"):
            document = json.loads(
                (root / "contracts/openapi" / (service + ".yaml")).read_text(
                    encoding="utf8"
                )
            )
            spec = document["components"]["schemas"]["Problem"]
            validator = Draft202012Validator(spec)
            validator.validate(vector)
            for key in ["type", "title", "status", "code", "request_id"]:
                self.assertFalse(
                    validator.is_valid({k: v for k, v in vector.items() if k != key})
                )
            for change in [{"status": 200}, {"stack": "debug"}, {"status": "403"}]:
                self.assertFalse(validator.is_valid({**vector, **change}))

    def test_catalog_events(self):
        for name in ("catalog.sku.revised.v1", "catalog.alias.changed.v1"):
            schema = json.loads(
                (root / "contracts/events" / (name + ".json")).read_text()
            )
            Draft202012Validator.check_schema(schema)
            validator = Draft202012Validator(
                schema, format_checker=Draft202012Validator.FORMAT_CHECKER
            )
            payload = dict.fromkeys(
                ("id", "tenant_id", "entity_id", "sku_id", "revision_id"),
                "11111111-1111-4111-8111-111111111111",
            )
            payload.update(name=name, version=1, created_at="2026-12-13T00:00:00Z")
            validator.validate(payload)
            for change in [
                {"version": 0},
                {"tenant_id": "invalid"},
                {"name": "other"},
                {"brand": "unnecessary"},
            ]:
                self.assertFalse(validator.is_valid({**payload, **change}))

    def test_foundation(self):
        for service in ["core", "internal", "ai"]:
            path = root / "contracts/openapi" / (service + ".yaml")
            self.assertTrue(path.exists(), path)
            doc = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(doc["openapi"], "3.1.0")
            validate(doc)
            if service == "core":
                self.assertEqual(set(doc["paths"]), set(operations))
                for name, verbs in operations.items():
                    self.assertEqual(set(doc["paths"][name]), set(verbs.split()))
            for route, actions in doc["paths"].items():
                for verb, spec in actions.items():
                    params = {p["name"] for p in spec["parameters"]}
                    self.assertTrue({"X-Request-Id", "traceparent"} <= params)
                    if verb != "get":
                        self.assertIn("Idempotency-Key", params)
                        self.assertIn("requestBody", spec)
                    if verb == "patch" or route.endswith("/activate"):
                        self.assertIn("If-Match", params)
                    self.assertIn("default", spec["responses"])
                    self.assertIn("operationId", spec)


if __name__ == "__main__":
    unittest.main()
