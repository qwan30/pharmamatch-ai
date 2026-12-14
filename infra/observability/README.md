# Local observability for synthetic PharmaMatch data

The optional Compose project joins the running WP01 network. Four HTTP probes check the web login and readiness of Core, Dispatcher and AI. OTLP traces go to Tempo. Prometheus scrapes metrics from the Collector, Tempo and the probes. The log exporter emits batch counts. Alertmanager groups alerts by name, service and reason, then sends firing and resolved notifications to a local operator log. No remote notification service is configured.

## Start and inspect

Set `PM_OTLP_TRACES_ENDPOINT=http://otel-collector:4318/v1/traces` in the shell that runs `make up` to opt in to Core, dispatcher, Copilot, extraction and matching traces before starting this profile. Each dispatched job starts a fresh trace linked to its original Core span. The dispatcher passes its current parent to the worker separately from the durable origin. Export runs in a bounded background queue. A collector outage can lose spans and must never roll back a business transaction.

The readiness probe generates regular requests. `TraceDeliveryStalled` warns when Core stays healthy but HTTP trace intake stops, including when trace export is disabled. Other HTTP producers can mask a partial outage. Check a specific request ID in Tempo when investigating one service.

Set `PM_GRAFANA_PASSWORD` to a unique local secret through the shell environment. If Compose uses a different network name, set `PM_APPLICATION_NETWORK` to its default network. From this directory, run the following commands.

```sh
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail 20 operator-log
```

Open [Grafana](http://127.0.0.1:13000) as admin and select the PharmaMatch folder. See the [Prometheus targets](http://127.0.0.1:19090/targets) and [alert states](http://127.0.0.1:19090/alerts). Core and web share Keycloak's network namespace, so their probe addresses use the Keycloak service name. Application services do not depend on the monitoring project.

The local project uses versioned image tags. Resolve, scan and pin digests separately for release. Prometheus retains up to one day or 256 MB of blocks. Tempo retains an hour of blocks in its container. Grafana provisions dashboards at startup. Stop with `docker compose down` from this directory. Bring down monitoring before removing the WP01 network.

## Check the package

Python uses the standard library and PyYAML for local configuration tests. Run the remaining commands against the running Compose services to check the actual binaries and synthetic trace flow.

```sh
(cd ../.. && python -m unittest discover -s infra/observability/tests -v)
docker compose exec -T otel-collector /otelcol-contrib validate --config=/etc/otelcol/config.yaml
docker compose exec -T prometheus promtool check config /etc/prometheus/prometheus.yaml
docker compose exec -T -w /etc/prometheus/tests prometheus promtool test rules alerts.yaml
docker compose exec -T alertmanager amtool check-config /etc/alertmanager/local.yaml
python tests/live.py
```

The live probe checks the six provisioned dashboards, executes each PromQL query, and lists panels with no samples. It submits a synthetic OTLP span with a random marker in the resource, scope, span attributes, status and event. It verifies that Tempo retains the trace name and service without the marker. This check exercises the collector path only. It does not prove application redaction, SDK instrumentation, threshold tuning or Langfuse delivery.

## Producer contract and gaps

Use the internal endpoints `otel-collector:4317` for OTLP gRPC and `http://otel-collector:4318` for OTLP HTTP. The loopback HTTP test port is 14318. Use bounded asynchronous export queues. Dropped spans must leave database audit processing intact.

The private Prometheus target `keycloak:9191/metrics` uses Core's shared network namespace. Port 9191 has no host mapping. A separate listener runs only if `PM_METRICS_TENANTS` names the monitored organizations explicitly. The development Compose project supplies the two seeded UUIDs. Every 15 seconds Core reads one forced-RLS transaction per organization under a four-second overall timeout. Missing organizations or failed queries invalidate the sample. The endpoint returns 503 until all configured organizations contribute. No tenant, path, token or document labels are exported. The request histogram covers the public Core listener, including health checks.

The application aggregates counts, the oldest due pending job, the oldest overdue outbox item, stock ledger discrepancies, the highest daily budget fraction and changes since the active catalog generation started. Current match dispositions are gauges because review can change a decision. The job lease expiry count covers recorded attempts. The specification names the current dead-letter gauge `job_dead_letter_total`. This name triggers the Prometheus counter-suffix lint warning. Do not apply rate functions to this gauge. The local backup command atomically publishes one timestamp to a dedicated read-only mount. Missing, failed, future or older-than-24-hour snapshots report zero. Successful capture and a tested restore are separate checks. If the marker cannot be written, the backup command reports a warning and the previous timestamp can remain until it ages out. Only the local synthetic profile uses this mount.

Prometheus series names appear in `alerts/rules.yaml` and `dashboards/*.json`. Use cumulative counters for event rates and duration histograms in seconds. Core reports HTTP status codes as three-digit strings. Provider events distinguish synthetic primary and fallback calls, 429, specific 5xx codes, success and other outcomes. Budget blocks are excluded from requests. Cost is the estimated micro-USD sum divided by one million. Use gauges for unresolved dead letters (`job_dead_letter_total` per the spec), oldest pending age, outbox lag, index lag, stock mismatch count, highest daily budget ratio, disk use ratio, last scheduled backup success and policy regression state. Only one producer should report a given global balance or offline result. Expose offline metrics for a single evaluated policy per split. Keep live decision volumes separate from labeled precision. Order transitions come from outbox events. Approval and job histograms use completed intervals. Invoice exceptions and matching reasons represent current state. The Core API counter covers its own failed user and system audit inserts. Other processes keep independent counters. Copilot denial counts include denied runs and authorization refusals before execution, with bounded reason labels.

### Local resource and offline samples

Run the following from the repository root with both Compose projects running. Omit the optional argument for resource measurements alone.

```sh
python -m infra.observability.snapshot --comparison "$PM_VERIFY_COMPARISON"
```

The command reads Docker stats on the selected local engine and filesystem capacity from the PostgreSQL container. The filesystem is inside Docker. Also monitor free space on the host drive that stores the Docker disk image. The optional development comparison must pass the existing file checksums, eight-method profile and synthetic settings. The matching dashboard shows row precision for verified identifiers, the one-sided 95% lower bound for independent group success, and recall at 10 for the gated hybrid method. The group and row statistics have different denominators. This command publishes no production accuracy or calibrated policy verdict.

Each invocation sends one snapshot to the loopback collector. The exporter expires inactive series after five minutes. Repeat at least once per minute during local observation, including when exercising disk alerts. Continuous monitoring requires a scheduled producer. There is no database connection or Docker socket in the collector. Missing samples remain unknown. The stub does not stream model tokens or run an enabled calibrated policy. The matching worker sends retrieval spans to Tempo. Live per-branch retrieval histograms and remote provider monitoring still require instrumentation.

The demo API alert requires 100 requests in five minutes. Three cross-tenant denials in five minutes trigger an alert. A sustained rate of provider 429 or 5xx responses for five minutes triggers a warning. Tune these choices after observing a representative workload.

## Data handling and outage checks

Only trusted synthetic producers may access this local network. Strip sensitive values before logging or exporting. The collector removes unrestricted attributes, names, status messages and log bodies. Use fixed metric names, units and enum values. Never attach user data, credentials, signed URLs, prompts, hidden reasoning or document text to labels, trace state, links, exemplars or schema URLs. Async links should contain identifiers only. The collector does not validate arbitrary values in those fields. Keep production traffic off this local stack.


For the isolated synthetic outage exercise, first verify a recorded trace and a committed, audited transaction. Stop only `otel-collector` in this project and isolate the test Langfuse endpoint. Repeat the transaction with a fresh idempotency key and confirm exactly one business event and one corresponding audit entry. Check `TelemetryUnavailable` in Prometheus and the operator log after a minute plus scrape and grouping delays. Restart the collector, restore the test connection and verify a new trace and a resolved notification. Record times and sanitized evidence under `artifacts/wp12`. To exercise a receiver outage without stopping monitoring services, point the opt-in trace endpoint at an unused local loopback port in the application containers, verify a fresh audited transaction and check for `TraceDeliveryStalled` after the three-minute observation window and two-minute hold. Restore the collector endpoint and confirm resolution.


## Optional Langfuse export

By default AI spans stay on the local OTLP path when enabled. To configure a separately approved synthetic environment, inject both `PM_LANGFUSE_ORIGIN` (an HTTPS origin without path, query, userinfo or fragment) and `PM_LANGFUSE_BASIC` (the base64 encoding of the public key, a colon and the secret key) into only the AI API, extraction and matching processes through the environment's secret manager. Keep the credentials out of the repository, Compose defaults, command lines and logs. Restart those processes after rotating credentials. The ordinary stack omits these settings.

The [Langfuse OTLP endpoint](https://langfuse.com/integrations/native/opentelemetry) receives a separate copy of metadata-only spans at `/api/public/otel/v1/traces`. Each sink has its own queue of 256 spans, batches of up to 64, and a one-second HTTP timeout per operation. Redirects and environment proxies are disabled. Only fixed operation and service names, parentage, generated IDs, timing, flags and error status are exported. Prompts, documents, tool arguments, credentials, results and exception details never become span attributes. This exporter is best effort. Database audit events remain the durable record. The delivery alerts monitor the local Collector. They do not guarantee delivery to Langfuse.
