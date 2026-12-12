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
