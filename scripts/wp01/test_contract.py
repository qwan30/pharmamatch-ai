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
    "/portal-deliveries": "get post",
    "/portal-deliveries/{documentId}/retry": "post",
    "/delivery-reviews": "get",
    "/delivery-reviews/{documentId}/decide": "post",
    "/invoices/{invoiceId}/pilot": "get post",
    "/documents/upload-url": "post",
    "/documents/upload/{token}": "put",
    "/documents/{documentId}/finalize": "post",
    "/documents": "get",
    "/documents/{documentId}": "get",
    "/documents/{documentId}/preview-url": "get",
    "/documents/download/{token}": "get",
    "/documents/{documentId}/cancel": "post",
    "/documents/{documentId}/retry": "post",
    "/documents/{documentId}/extracted": "get",
    "/documents/{documentId}/pages/{pageNo}/image-url": "get",
    "/documents/{documentId}/matches": "get",
    "/documents/{documentId}/rematch": "post",
    "/documents/{documentId}/apply": "post",
    "/review/tasks": "get",
    "/review/tasks/{taskId}": "get",
    "/review/tasks/{taskId}/claim": "post",
    "/review/tasks/{taskId}/release": "post",
    "/review/tasks/{taskId}/correct": "post",
    "/review/tasks/{taskId}/decide": "post",
    "/purchase-requests": "get post",
    "/purchase-requests/{requestId}": "get",
    "/purchase-requests/{requestId}/sourcing/preview": "post",
    "/purchase-requests/{requestId}/sourcing/commit": "post",
    "/purchase-requests/{requestId}/cancel": "post",
    "/purchase-orders": "get post",
    "/purchase-orders/{poId}": "get patch",
    "/purchase-orders/{poId}/revisions": "get",
    "/purchase-orders/{poId}/submit": "post",
    "/purchase-orders/{poId}/approve": "post",
    "/purchase-orders/{poId}/reject": "post",
    "/purchase-orders/{poId}/revise": "post",
    "/purchase-orders/{poId}/dispatch": "post",
    "/purchase-orders/{poId}/cancel": "post",
    "/purchase-orders/{poId}/close": "post",
    "/approvals": "get",
    "/goods-receipts": "get post",
    "/goods-receipts/{receiptId}": "get",
    "/goods-receipts/{receiptId}/post": "post",
    "/goods-receipts/{receiptId}/cancel": "post",
    "/inventory/stock": "get",
    "/inventory/lots": "get",
    "/inventory/movements": "get",
    "/inventory/lots/{lotId}/disposition": "post",
    "/inventory/adjustments": "get post",
    "/inventory/adjustments/{adjustmentId}/approve": "post",
    "/inventory/adjustments/{adjustmentId}/reject": "post",
    "/inventory/returns": "get post",
    "/inventory/returns/{returnId}/approve": "post",
    "/inventory/returns/{returnId}/reject": "post",
    "/invoices": "get post",
    "/invoices/{invoiceId}": "get",
    "/invoices/{invoiceId}/reconcile": "post",
    "/invoices/{invoiceId}/issues/{issueId}/resolve": "post",
    "/invoices/{invoiceId}/accept": "post",
    "/invoices/{invoiceId}/reject": "post",
    "/copilot/threads": "get post",
    "/copilot/threads/{threadId}": "get delete",
    "/copilot/threads/{threadId}/messages": "post",
    "/copilot/threads/{threadId}/research-messages": "post",
    "/copilot/threads/{threadId}/turns/{turnId}/events": "get",
    "/copilot/threads/{threadId}/turns/{turnId}/cancel": "post",
    "/copilot/proposals/{proposalId}": "get",
    "/copilot/proposals/{proposalId}/confirm": "post",
    "/copilot/proposals/{proposalId}/cancel": "post",
    "/catalog/index/status": "get",
    "/catalog/index/rebuild": "post",
    "/ai/trace": "get",
    "/ai/usage": "get",
    "/jobs": "get",
    "/jobs/{jobId}": "get",
    "/jobs/{jobId}/retry": "post",
    "/jobs/{jobId}/cancel": "post",
    "/events": "get",
    "/dashboard": "get",
    "/reports/procurement": "get",
    "/reports/impact": "get post",
    "/reports/ai-quality": "get",
    "/eval-runs": "get post",
    "/eval-runs/{id}": "get",
    "/exports": "get post",
    "/exports/{id}": "get",
    "/exports/{id}/download-url": "get",
    "/reports/download/{token}": "get",
}
internal_operations = {
    "/eval-results": "post",
    "/health/ready": "get",
    "/jobs/{jobId}/claim": "post",
    "/jobs/{jobId}/heartbeat": "post",
    "/jobs/{jobId}/complete": "post",
    "/jobs/{jobId}/fail": "post",
    "/jobs/{jobId}/match-candidates": "post",
    "/documents/{documentId}/scan-result": "post",
    "/documents/{documentId}/quarantine-content": "get",
    "/documents/{documentId}/extraction-result": "post",
    "/documents/{documentId}/artifacts/{artifactName}": "put",
    "/documents/{documentId}/match-result": "post",
    "/catalog/index-snapshot": "get",
    "/catalog/index/generations/{generationId}/promote": "post",
    "/ai/budget/reserve": "post",
    "/ai/usage": "post",
    "/copilot/tools/{toolName}": "post",
}
ai_operations = {
    "/health/live": "get",
    "/health/ready": "get",
    "/ai/v1/jobs/dispatch": "post",
    "/ai/v1/scan": "post",
    "/ai/v1/extract": "post",
    "/ai/v1/match": "post",
    "/ai/v1/index/rebuild": "post",
    "/internal/v1/copilot/turn": "post",
    "/internal/v1/copilot/research/turn": "post",
}


class ContractTests(unittest.TestCase):
    def test_private_prometheus_scrape_contract(self):
        spec = json.loads((root / "contracts/openapi/metrics.yaml").read_bytes())
        validate(spec)
        self.assertEqual(list(spec["paths"]), ["/metrics"])
        self.assertEqual(list(spec["paths"]["/metrics"]), ["get"])
        for service in ("core", "internal", "ai"):
            public = json.loads(
                (root / f"contracts/openapi/{service}.yaml").read_bytes()
            )
            self.assertNotIn("/metrics", public["paths"])

    def test_operational_routes_are_assigned_to_their_live_suites(self):
        packages = {
            "/copilot/": "WP09",
            "/internal/v1/copilot/": "WP09",
            "/dashboard": "WP10",
            "/reports/": "WP10",
            "/exports": "WP10",
            "/eval-": "WP11",
        }
        for service in ("core", "internal", "ai"):
            spec = root / f"contracts/openapi/{service}.yaml"
            for path, methods in json.loads(spec.read_text(encoding="utf8"))[
                "paths"
            ].items():
                for prefix, expected in packages.items():
                    if path.startswith(prefix):
                        for op in methods.values():
                            self.assertEqual(
                                op.get("x-work-package"), expected, op["operationId"]
                            )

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

    def test_wp03_events(self):
        uid = "11111111-1111-4111-8111-111111111111"
        sha = "a" * 64
        trace = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
        samples = {
            "document.upload.finalized.v1": (
                "DOCUMENT",
                {
                    "document_id": uid,
                    "job_id": uid,
                    "stage": "DOCUMENT_SCAN",
                    "queue": "scan",
                    "sha256": sha,
                },
            ),
            "document.scan.passed.v1": (
                "DOCUMENT",
                {
                    "document_id": uid,
                    "job_id": uid,
                    "scan_result_id": uid,
                    "detected_mime": "application/pdf",
                    "server_sha256": sha,
                },
            ),
            "document.scan.rejected.v1": (
                "DOCUMENT",
                {
                    "document_id": uid,
                    "job_id": uid,
                    "scan_result_id": uid,
                    "reason_codes": ["PDF_JAVASCRIPT"],
                },
            ),
            "job.dead_lettered.v1": (
                "JOB",
                {
                    "job_id": uid,
                    "stage": "DOCUMENT_SCAN",
                    "attempt_count": 4,
                    "error_code": "SCAN_TIMEOUT",
                },
            ),
        }
        for name, (agg_type, data) in samples.items():
            schema = json.loads(
                (root / "contracts/events" / (name + ".json")).read_text(
                    encoding="utf-8"
                )
            )
            Draft202012Validator.check_schema(schema)
            validator = Draft202012Validator(
                schema, format_checker=Draft202012Validator.FORMAT_CHECKER
            )
            payload = {
                "event_id": uid,
                "event_type": name,
                "schema_version": 1,
                "tenant_id": uid,
                "aggregate_type": agg_type,
                "aggregate_id": uid,
                "aggregate_version": 1,
                "occurred_at": "2026-12-13T00:00:00Z",
                "traceparent": trace,
                "data": data,
            }
            validator.validate(payload)
            for bad in [
                {"schema_version": 2},
                {"tenant_id": "invalid"},
                {"event_type": "other"},
                {"raw_text": "forbidden"},
            ]:
                self.assertFalse(validator.is_valid({**payload, **bad}))

    def test_wp04_events_and_document_ir(self):
        uid = "11111111-1111-4111-8111-111111111111"
        sha = "b" * 64
        trace = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
        events = {
            "document.extraction.completed.v1": {
                "document_id": uid,
                "run_id": uid,
                "job_id": uid,
                "extraction_method": "XLSX_DETERMINISTIC",
                "extraction_status": "NEEDS_REVIEW",
                "page_count": 1,
                "row_count": 4,
            },
            "document.extraction.failed.v1": {
                "document_id": uid,
                "run_id": uid,
                "job_id": uid,
                "error_code": "PROVIDER_429",
                "retryable": True,
            },
        }
        for name, data in events.items():
            schema = json.loads(
                (root / "contracts/events" / (name + ".json")).read_text(
                    encoding="utf-8"
                )
            )
            Draft202012Validator.check_schema(schema)
            validator = Draft202012Validator(
                schema, format_checker=Draft202012Validator.FORMAT_CHECKER
            )
            payload = {
                "event_id": uid,
                "event_type": name,
                "schema_version": 1,
                "tenant_id": uid,
                "aggregate_type": "DOCUMENT_RUN",
                "aggregate_id": uid,
                "aggregate_version": 1,
                "occurred_at": "2026-12-13T00:00:00Z",
                "traceparent": trace,
                "data": data,
            }
            validator.validate(payload)
            self.assertFalse(validator.is_valid({**payload, "unexpected": True}))

        ir_schema = json.loads(
            (root / "contracts/schemas/document-ir.v1.json").read_text(encoding="utf-8")
        )
        Draft202012Validator.check_schema(ir_schema)
        ir_validator = Draft202012Validator(
            ir_schema, format_checker=Draft202012Validator.FORMAT_CHECKER
        )
        ir_sample = {
            "schemaVersion": "1.0",
            "documentId": uid,
            "runId": uid,
            "documentType": "SUPPLIER_QUOTE",
            "extractionMethod": "XLSX_DETERMINISTIC",
            "extractionStatus": "NEEDS_REVIEW",
            "confidence": 0.94,
            "parserVersion": "xlsx-v1",
            "modelVersion": "stub-v1",
            "promptVersion": "extract-v1",
            "headers": {
                "supplierName": "Synthetic Labs",
                "referenceNo": "Q-2026-001",
                "issueDate": "2026-12-13",
                "validUntil": "2026-12-31",
                "currency": "VND",
                "netTotalVnd": "1900000",
                "taxTotalVnd": "95000",
                "grossTotalVnd": "1995000",
                "evidenceIds": ["ev_hdr_1"],
                "provenance": "DETERMINISTIC",
            },
            "pages": [
                {
                    "pageNo": 1,
                    "routing": "SHEET",
                    "widthPx": None,
                    "heightPx": None,
                    "rotationDeg": 0,
                    "artifactKey": None,
                    "checksum": sha,
                    "textQuality": 1.0,
                }
            ],
            "rows": [
                {
                    "sourceRowKey": "Sheet1:R2",
                    "ordinal": 1,
                    "rawName": "Paracetamol 500mg Hop 100",
                    "normalizedName": "paracetamol 500mg",
                    "supplierSku": "SUP-001",
                    "barcode": None,
                    "brand": "SynPara",
                    "ingredientsRaw": ["Paracetamol"],
                    "strengthRaw": ["500 mg"],
                    "dosageForm": "tablet",
                    "route": "oral",
                    "releaseType": "immediate",
                    "manufacturer": "Synthetic Labs",
                    "packRaw": "Hop 10 vi x 10 vien",
                    "lotNumber": None,
                    "expiryDate": None,
                    "qtyPacks": 20,
                    "orderUnit": "box",
                    "unitPriceVnd": "95000",
                    "priceBasis": "NET",
                    "taxBps": 500,
                    "lineTotalVnd": "1900000",
                    "notes": None,
                    "provenance": "DETERMINISTIC",
                    "confidence": 0.98,
                    "evidenceIds": ["ev_row_1"],
                    "warnings": [],
                    "issues": [],
                    "promptInjectionFlags": [],
                }
            ],
            "evidenceAnchors": [
                {
                    "evidenceId": "ev_row_1",
                    "artifactId": uid,
                    "sourceType": "SHEET",
                    "pageNo": 1,
                    "bbox": None,
                    "sheetName": "Sheet1",
                    "cellRef": "A2:G2",
                    "textSpan": {"start": 0, "end": 25},
                    "rawText": "Paracetamol 500mg Hop 100",
                    "artifactSha256": sha,
                }
            ],
            "warnings": [],
            "promptInjectionFlags": [],
            "issues": [],
        }
        ir_validator.validate(ir_sample)
        self.assertFalse(ir_validator.is_valid({**ir_sample, "schemaVersion": "2.0"}))
        bad_row = {**ir_sample["rows"][0], "unitPriceVnd": "95000.50"}
        self.assertFalse(ir_validator.is_valid({**ir_sample, "rows": [bad_row]}))

    def test_wp05_events_and_gate_vectors(self):
        uid = "11111111-1111-4111-8111-111111111111"
        sha = "c" * 64
        trace = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
        events = {
            "document.match.completed.v1": (
                "DOCUMENT_RUN",
                {
                    "document_id": uid,
                    "match_run_id": uid,
                    "job_id": uid,
                    "policy_version": "match-policy-v1",
                    "auto_matched_count": 1,
                    "needs_review_count": 2,
                    "rejected_conflict_count": 1,
                },
            ),
            "catalog.index.promoted.v1": (
                "CATALOG_INDEX",
                {
                    "generation_id": uid,
                    "collection_name": "pm_catalog_g0001",
                    "indexed_sku_count": 120,
                    "checksum": sha,
                },
            ),
        }
        for name, (agg_type, data) in events.items():
            schema = json.loads(
                (root / "contracts/events" / (name + ".json")).read_text(
                    encoding="utf-8"
                )
            )
            Draft202012Validator.check_schema(schema)
            validator = Draft202012Validator(
                schema, format_checker=Draft202012Validator.FORMAT_CHECKER
            )
            payload = {
                "event_id": uid,
                "event_type": name,
                "schema_version": 1,
                "tenant_id": uid,
                "aggregate_type": agg_type,
                "aggregate_id": uid,
                "aggregate_version": 1,
                "occurred_at": "2026-12-13T00:00:00Z",
                "traceparent": trace,
                "data": data,
            }
            validator.validate(payload)
            self.assertFalse(validator.is_valid({**payload, "unexpected": True}))

        vec_path = root / "contracts/identity-rules/gate-test-vectors.jsonl"
        lines = [
            line
            for line in vec_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertGreaterEqual(len(lines), 200)
        seen_ids = set()
        seen_conflicts = set()
        for line in lines:
            vec = json.loads(line)
            self.assertNotIn(vec["id"], seen_ids)
            seen_ids.add(vec["id"])
            exp = vec["expected"]
            for i in range(1, 12):
                g = f"G{i:02d}"
                self.assertIn(exp[g], {"PASS", "UNKNOWN", "CONFLICT", "NOT_APPLICABLE"})
                if exp[g] == "CONFLICT":
                    seen_conflicts.add(g)
        self.assertTrue({f"G{i:02d}" for i in range(1, 11)} <= seen_conflicts)

    def test_wp06_events_and_zero_override(self):
        uid = "11111111-1111-4111-8111-111111111111"
        trace = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
        events = {
            "review.task.decided.v1": (
                "REVIEW_TASK",
                {
                    "task_id": uid,
                    "document_id": uid,
                    "row_id": uid,
                    "decision": "CONFIRM_MATCH",
                    "selected_sku_id": uid,
                },
            ),
            "document.applied.v1": (
                "DOCUMENT",
                {
                    "document_id": uid,
                    "declared_type": "SUPPLIER_QUOTE",
                    "applied_row_count": 3,
                    "excluded_row_count": 1,
                },
            ),
        }
        for name, (agg_type, data) in events.items():
            schema = json.loads(
                (root / "contracts/events" / (name + ".json")).read_text(
                    encoding="utf-8"
                )
            )
            Draft202012Validator.check_schema(schema)
            validator = Draft202012Validator(
                schema, format_checker=Draft202012Validator.FORMAT_CHECKER
            )
            payload = {
                "event_id": uid,
                "event_type": name,
                "schema_version": 1,
                "tenant_id": uid,
                "aggregate_type": agg_type,
                "aggregate_id": uid,
                "aggregate_version": 1,
                "occurred_at": "2026-12-13T00:00:00Z",
                "traceparent": trace,
                "data": data,
            }
            validator.validate(payload)
            self.assertFalse(validator.is_valid({**payload, "unexpected": True}))

        core = json.loads(
            (root / "contracts/openapi/core.yaml").read_text(encoding="utf-8")
        )
        decision_enum = core["components"]["schemas"]["ReviewDecisionInput"][
            "properties"
        ]["decision"]["enum"]
        self.assertEqual(
            set(decision_enum), {"CONFIRM_MATCH", "EXCLUDE_ROW", "ESCALATE"}
        )

    def test_match_worker_cannot_submit_human_decisions(self):
        internal = json.loads(
            (root / "contracts/openapi/internal.yaml").read_text(encoding="utf-8")
        )
        row = internal["components"]["schemas"]["RowMatchResult"]
        self.assertCountEqual(
            row["properties"]["decision"]["enum"],
            ["AUTO_MATCHED", "NEEDS_REVIEW", "UNMATCHED", "REJECTED_CONFLICT"],
        )

    def test_wp07_events_and_simulation_contract(self):
        uid = "11111111-1111-4111-8111-111111111111"
        sha = "c" * 64
        trace = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
        events = {
            "purchase_order.submitted.v1": {
                "purchase_order_id": uid,
                "po_no": "PO-2026-0001",
                "revision_id": uid,
                "revision_no": 1,
                "snapshot_hash": sha,
                "total_vnd": "21000000",
                "required_approvals": 2,
            },
            "purchase_order.approved.v1": {
                "purchase_order_id": uid,
                "po_no": "PO-2026-0001",
                "revision_id": uid,
                "snapshot_hash": sha,
                "approver_id": uid,
                "step_no": 1,
                "po_status": "SUBMITTED",
            },
            "purchase_order.dispatched.v1": {
                "purchase_order_id": uid,
                "po_no": "PO-2026-0001",
                "revision_id": uid,
                "attempt_id": uid,
                "external_ref": "SIM-PO-20260001",
                "dispatch_status": "DISPATCHED",
                "simulation": True,
            },
        }
        for name, data in events.items():
            schema = json.loads(
                (root / "contracts/events" / (name + ".json")).read_text(
                    encoding="utf-8"
                )
            )
            Draft202012Validator.check_schema(schema)
            validator = Draft202012Validator(
                schema, format_checker=Draft202012Validator.FORMAT_CHECKER
            )
            payload = {
                "event_id": uid,
                "event_type": name,
                "schema_version": 1,
                "tenant_id": uid,
                "aggregate_type": "PURCHASE_ORDER",
                "aggregate_id": uid,
                "aggregate_version": 1,
                "occurred_at": "2026-12-13T00:00:00Z",
                "traceparent": trace,
                "data": data,
            }
            validator.validate(payload)
            self.assertFalse(validator.is_valid({**payload, "unexpected": True}))
            if name == "purchase_order.dispatched.v1":
                self.assertFalse(
                    validator.is_valid(
                        {**payload, "data": {**data, "simulation": False}}
                    )
                )
                self.assertFalse(
                    validator.is_valid(
                        {**payload, "data": {**data, "external_ref": "REAL-PO-123456"}}
                    )
                )

    def test_wp08_events_and_zero_payment_contract(self):
        uid = "11111111-1111-4111-8111-111111111111"
        trace = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
        events = {
            "goods_receipt.posted.v1": (
                "GOODS_RECEIPT",
                {
                    "receipt_id": uid,
                    "receipt_no": "GR-2026-0001",
                    "purchase_order_id": uid,
                    "warehouse_id": uid,
                    "po_status": "PARTIALLY_RECEIVED",
                    "accepted_base_units": 1200,
                    "quarantined_base_units": 0,
                    "rejected_base_units": 0,
                },
            ),
            "inventory.adjustment_approved.v1": (
                "INVENTORY_ADJUSTMENT",
                {
                    "adjustment_id": uid,
                    "warehouse_id": uid,
                    "lot_id": uid,
                    "sku_id": uid,
                    "adjustment_type": "COUNT_LOSS",
                    "delta_base_units": -10,
                    "approver_id": uid,
                },
            ),
            "supplier_invoice.reconciled.v1": (
                "SUPPLIER_INVOICE",
                {
                    "invoice_id": uid,
                    "invoice_no": "INV-2026-0001",
                    "supplier_id": uid,
                    "invoice_status": "ACCEPTED",
                    "blocking_issue_count": 0,
                    "total_vnd": "1995000",
                    "payment_initiated": False,
                },
            ),
            "purchase_order.closed.v1": (
                "PURCHASE_ORDER",
                {
                    "purchase_order_id": uid,
                    "po_no": "PO-2026-0001",
                    "closed_by": uid,
                    "received_packs": 20,
                    "accepted_invoice_count": 1,
                },
            ),
        }
        for name, (agg_type, data) in events.items():
            schema = json.loads(
                (root / "contracts/events" / (name + ".json")).read_text(
                    encoding="utf-8"
                )
            )
            Draft202012Validator.check_schema(schema)
            validator = Draft202012Validator(
                schema, format_checker=Draft202012Validator.FORMAT_CHECKER
            )
            payload = {
                "event_id": uid,
                "event_type": name,
                "schema_version": 1,
                "tenant_id": uid,
                "aggregate_type": agg_type,
                "aggregate_id": uid,
                "aggregate_version": 1,
                "occurred_at": "2026-12-13T00:00:00Z",
                "traceparent": trace,
                "data": data,
            }
            validator.validate(payload)
            self.assertFalse(validator.is_valid({**payload, "unexpected": True}))
            if name == "supplier_invoice.reconciled.v1":
                self.assertFalse(
                    validator.is_valid(
                        {**payload, "data": {**data, "payment_initiated": True}}
                    )
                )

    def test_copilot_tool_schemas(self):
        uid = "11111111-1111-4111-8111-111111111111"
        examples = {
            "search_catalog": {"query": "SYN-PM-0101", "limit": 5},
            "get_sku": {"skuId": uid},
            "get_inventory": {"skuId": uid, "warehouseId": uid},
            "compare_offers": {"skuId": uid, "warehouseId": uid, "qtyPacks": 20},
            "get_document_status": {"documentId": uid},
            "list_review_tasks": {"documentId": uid, "limit": 20},
            "get_purchase_status": {"poId": uid},
            "get_invoice_exceptions": {"invoiceId": uid},
            "preview_purchase_draft": {
                "warehouseId": uid,
                "supplierId": uid,
                "lines": [
                    {
                        "skuId": uid,
                        "skuRevisionId": uid,
                        "offerRevisionId": uid,
                        "qtyPacks": 20,
                    }
                ],
            },
            "propose_purchase_draft": {"previewId": uid},
            "get_weekly_procurement_snapshot": {
                "warehouseId": uid,
                "weekStartVn": "2026-12-07",
                "asOf": "2026-12-10T04:00:00Z",
            },
            "optimize_weekly_procurement": {
                "warehouseId": uid,
                "weekStartVn": "2026-12-07",
                "budgetCapVnd": 500000000,
                "asOf": "2026-12-10T04:00:00Z",
            },
        }
        directory = root / "contracts/schemas/tools"
        self.assertEqual(
            {p.name for p in directory.glob("*.json")},
            {f"{key}.v1.json" for key in examples},
        )
        for tool, args in examples.items():
            with self.subTest(tool=tool):
                schema = json.loads(
                    (directory / (tool + ".v1.json")).read_text(encoding="utf-8")
                )
                Draft202012Validator.check_schema(schema)
                validator = Draft202012Validator(
                    schema, format_checker=Draft202012Validator.FORMAT_CHECKER
                )
                validator.validate(args)
                if tool == "get_purchase_status":
                    validator.validate({"receiptId": uid})
                    self.assertFalse(
                        validator.is_valid({"receiptId": uid, "poId": uid})
                    )
                    self.assertFalse(validator.is_valid({}))
                for reserved in ("tenantId", "actorId", "operation"):
                    self.assertFalse(validator.is_valid({**args, reserved: uid}))

    def test_foundation(self):
        expected_map = {
            "core": operations,
            "internal": internal_operations,
            "ai": ai_operations,
        }
        for service in ["core", "internal", "ai"]:
            path = root / "contracts/openapi" / (service + ".yaml")
            self.assertTrue(path.exists(), path)
            doc = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(doc["openapi"], "3.1.0")
            validate(doc)
            expected = expected_map[service]
            self.assertEqual(set(doc["paths"]), set(expected))
            for name, verbs in expected.items():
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

    def test_supplier_portal_identity_is_response_only(self):
        doc = json.loads(
            (root / "contracts/openapi/core.yaml").read_text(encoding="utf-8")
        )
        grant_roles = doc["components"]["schemas"]["Grant"]["properties"]["roles"][
            "items"
        ]["enum"]
        member_roles = doc["components"]["schemas"]["Member"]["properties"]["roles"][
            "items"
        ]["enum"]
        add_member_roles = doc["components"]["schemas"]["AddMember"]["properties"][
            "roles"
        ]["items"]["enum"]
        self.assertIn("SupplierPortal", grant_roles)
        self.assertIn("SupplierPortal", member_roles)
        self.assertNotIn("SupplierPortal", add_member_roles)

    def test_decision_packet_schema(self):
        schema = json.loads(
            (root / "contracts/schemas/decision-packet.v1.json").read_text(encoding="utf-8")
        )
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(
            schema, format_checker=Draft202012Validator.FORMAT_CHECKER
        )
        as_of = "2026-12-10T04:00:00Z"
        feasible = {
            "status": "FEASIBLE",
            "certificate": "OPTIMAL",
            "scope": {"warehouseId": "wh-1", "weekStartVn": "2026-12-07", "requestId": "pr-1", "asOf": as_of},
            "asOf": as_of,
            "budgetCapVnd": 500000000,
            "totalVnd": "495000000",
            "remainingBudgetVnd": "5000000",
            "objectiveNum": 100,
            "objectiveDen": 1,
            "isMultiSupplier": False,
            "draftEligible": True,
            "allocations": [
                {
                    "requestLineId": "rl-1",
                    "offerId": "off-1",
                    "offerRevisionId": "off-1-r1",
                    "supplierId": "sup-1",
                    "skuId": "sku-1",
                    "skuRevisionId": "sku-1-r1",
                    "skuCode": "SYN-001",
                    "qtyPacks": 10,
                    "lineTotalVnd": "495000000",
                }
            ],
            "shortfalls": [],
            "excludedOffers": [],
            "excludedLots": [],
            "unprocessedDocuments": [],
            "reasons": [],
            "permittedScope": ["wh-1"],
            "nextSteps": ["Review draft proposal"],
            "evidenceRefs": [{"label": "PR-1", "href": "/purchase-requests/pr-1", "asOf": as_of}],
            "readCount": 1,
            "permittedCount": 1,
            "truncated": False,
        }
        validator.validate(feasible)
        self.assertFalse(validator.is_valid({**feasible, "allocations": []}))
        self.assertFalse(validator.is_valid({**feasible, "totalVnd": None}))

        incomplete = {
            "status": "INCOMPLETE",
            "certificate": "PENDING_DATA",
            "scope": {"warehouseId": "wh-1", "weekStartVn": "2026-12-07", "requestId": None, "asOf": as_of},
            "asOf": as_of,
            "budgetCapVnd": 500000000,
            "totalVnd": None,
            "remainingBudgetVnd": None,
            "isMultiSupplier": False,
            "draftEligible": False,
            "allocations": [],
            "reasons": ["MISSING_SHIPPING"],
            "permittedScope": ["wh-1"],
            "nextSteps": ["Complete missing offer shipping charges"],
            "evidenceRefs": [],
            "readCount": 1,
            "permittedCount": 1,
            "truncated": False,
        }
        validator.validate(incomplete)
        self.assertFalse(validator.is_valid({**incomplete, "draftEligible": True}))
        self.assertFalse(validator.is_valid({**incomplete, "allocations": feasible["allocations"]}))


if __name__ == "__main__":
    unittest.main()
