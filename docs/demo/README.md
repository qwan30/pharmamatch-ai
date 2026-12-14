# Local procurement demonstration

Use only synthetic accounts and files on the isolated Compose stack. Run the [quickstart](../../README.md) at the repository root and open [the local sign-in page](http://127.0.0.1:3180/login). Keycloak listens on loopback port 8180. Core and AI readiness are on ports 8181 and 8182 at `/health/ready`. Keep the generated password from `.env.wp01` private.

| Account | Seed access |
|---|---|
| `buyer` | Buyer in Hanoi and Saigon |
| `admin`, `manager` | Separate Hanoi administrators |
| `south` | Saigon administrator |

The isolated integration tests change selected memberships temporarily. Run the suites sequentially. Do not change an account's roles during the checks.

## Walkthrough

1. Run `make test-integration` to create uniquely tagged synthetic products, offers and documents. Choose Hanoi. View revisions and index status, then open a document to inspect extraction evidence and candidate gates. Resolve only verified identities. Keep unresolved conflicts in review or explicitly exclude them.
2. Read the latest run tag in `artifacts/wp09/live-copilot-ten-tools.log`. In Copilot, replace TAG in `Stock COP-TAG` with that tag. Follow the product citation. For the Hanoi seed warehouse, use `Compare 20 packs of COP-TAG at 11111111-0000-4000-8000-000000000001`. The stub uses explicit identifiers for follow-up messages.
3. Use `Draft 20 packs of COP-TAG at 11111111-0000-4000-8000-000000000001`. Inspect supplier, warehouse, 1,900,000 VND net, 95,000 VND tax and 1,995,000 VND total. Confirm only the simulation draft. Open the resulting order. Submission, independent approval and simulated dispatch each require their own authorized action.
4. Inspect the [receiving evidence](../../artifacts/verify/receiving-lots-inventory/) and [invoice evidence](../../artifacts/verify/three-way-invoice-reconcile/). The WP08 integration cases use separate fixtures for partial receipts, blocked over-receipts, lot quarantine and Finance acceptance. No payment occurs.
5. From Settings, open Audit, filter by action or request ID and expand the request for its trace. Switch organizations and use Back to check that the previous tenant's records disappear. Inspect the [audit screenshot](../../artifacts/verify/auth-and-tenant-isolation/audit.png).
6. In Reports, select a supplier and order status. Carry the filters into Exports, generate the file and verify the simulation watermark. Use [the Copilot evidence directory](../../artifacts/verify/procurement-copilot-and-ai-ops/) for the mobile proposal, reconnect, polling and comparison checks.
7. Run `make observability` for the local monitoring profile. Run the [worker recovery drill](../runbooks/01-worker-crash-restart.md) separately. Tear down monitoring with `docker compose -f infra/observability/compose.yaml down` and the application with `make down`. Preserve the named data volumes.

## Evaluation and performance

Use `make dp-bootstrap`, `make dataset` and `make eval-comparison` for a fresh development corpus and comparison. Use `make dataset-verify` for an existing corpus. Pass the final folder name to `make eval-report RUN_ID=<id>`. Set `PM_VERIFY_COMPARISON` to the comparison manifest for the browser check. An offline comparison is development evidence. The [golden dataset plan](../plan/golden-dataset-plan.md) describes the independent cases and protected files needed for release.

The optional `make eval-public-layouts` downloads a pinned subset of [Hyperbots, Synthetic Varied-Template Documents](https://huggingface.co/datasets/hyperbots-inc/synthetic-varied-templates/tree/a69449e18a4e6b542c810fa189ddca66885bb612) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It keeps the original JPEG bytes locally, checks SHA-256 and derives scanner and abstention results for paired quote, order and invoice layouts. No images enter the training set, business database or external model. The generated examples carry no verified human review for AT-38.

Install k6 on PATH. Use `make load LOAD_ARGS="--profile check"` for a short wiring check. The default `make load` runs a two-minute warm-up, one minute each at five and twenty users, ten minutes steady and thirty minutes of sustained reads at twenty users. Allow six seconds between stages for requests to finish. Virtual users share three synthetic accounts and wait five seconds between reads. Inspect `host.json` and `summary.json` under `artifacts/wp11/load/<id>/` for resource samples, queue lengths, error counts and endpoint percentiles. The separate `make load-baseline` command uses fixed aggregate pacing. Neither measures OCR throughput.

## Deployment limits

Cloud deployment, destructive database operations and calibrated automation require separate approval. Provisioning GKE, databases, persistent storage, networking and monitoring incurs charges. The single-node demo profile has no high availability guarantee. Review the Terraform plan, approved project and region, runner egress and protected secrets before any apply. Preserve recovery evidence before any separately approved teardown. See [release evidence](../release-checklist.md) and [runbooks](../runbooks/).
