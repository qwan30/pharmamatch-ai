# Model provider outage or rate limit

In **Operations → Processing jobs**, correlate the provider failure with the last job attempt and AI usage entries. Check the provider status and the tenant's remaining daily budget. Record timestamps, trace IDs, and error codes. Keep document contents and credentials out of the incident record.

Pause new work that needs the affected provider. Let the bounded repair and fallback limits stand. The deterministic parser, verified exact lookup, and procurement operations can remain available while upstream capability is degraded. Send incomplete extraction to review.

After the provider recovers, confirm budget headroom and retry one eligible synthetic job. Check its attempt count and usage settlement before resuming the queue. The deterministic failure exercise is in `tests/integration/test_wp04_extraction.py` under AT-33.
