# ADR 0005 · Copilot tool execution and draft authority

Core owns chat records, tool authorization, source links, and proposal state. Python runs the bounded graph with a signed, expiring grant for one turn. The grant carries no OIDC credential or database access.

- One turn allows up to three planning steps, six tools, two concurrent reads, and 45 seconds. Core rechecks the original actor's current membership and tool permission on every call.
- Core persists ordered events so the browser can resume after its last event ID. It builds source links from records read by the authorized tools.
- Confirming a proposal requires an explicit request, version, and idempotency key. Core checks expiry and revalidates SKU and offer revisions, price, supplier, and warehouse. The draft and proposal consumption commit together.
- The tool registry excludes submission, approval, dispatch, payment, role changes, and arbitrary SQL. Ambiguous or missing SKU identity requires clarification.

An OIDC token would give the graph the authority of an interactive user. A turn grant bounds that authority to the approved procurement tools and the turn's lifetime.

Verify actor and tenant isolation, stale and expired proposals, revocation, duplicate confirmation, unauthorized tool calls, and SSE replay. Record the model mode with the evidence.
