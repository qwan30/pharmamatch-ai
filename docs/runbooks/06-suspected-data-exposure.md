# Suspected tenant data exposure

Restrict the affected path and revoke affected sessions and credentials through the authorized operator controls. Pause the affected export or provider flow. Preserve audit events, request IDs, authorization decisions, and relevant configuration versions in restricted storage.

Determine which organizations, records, and actions were involved through the audit and service logs. Verify the isolation boundary for the affected SQL, browser session, object, and vector paths. Use synthetic accounts when reproducing the issue locally.

Before restoring access, verify revised permissions and tenant isolation with `make test-security`. For an actual deployment, hand incident notification decisions to the authorized incident owner. Document the scope and recovery evidence.
