# PharmaMatch AI foundation

Read the global rules in C:/Users/NITRO/.codex/plugins/marketplaces/ecc/AGENTS.md when working in that environment. Follow docs/spec (5).md for behavior and docs/design (2).md for visual decisions. Keep the four original inputs unchanged.

- Go Core owns all business writes, role checks, audit and integer VND. Never grant web or Python code business database access.
- Keep global identity bootstrap separate. Use *db.TenantTx for tenant repositories, forced RLS, composite tenant references and transaction-local roles.
- Use explicit preconditions and scoped idempotency. Never use a cached role to authorize a write.
- Keep browser tokens on the server and scope query keys to the selected organization.
- Use synthetic data only. Keep MODEL_MODE=stub and CALIBRATED_AUTO_ENABLED=false. Never send supplier orders or payments.
- Treat model output as untrusted. Human confirmation is required before proposed writes. Never override unknown identity or hard conflicts.
- Change contracts/openapi before implementation, regenerate clients with make generate, then check for drift. Never edit generated files by hand.
- Start with make bootstrap, make up, make migrate and make seed. Run make lint, make test, make test-contract, make test-integration, make test-security and make test-e2e. Use make down to stop the isolated stack.
- Record evidence under artifacts/wp01 and artifacts/verify. Keep later scenarios pending in docs/release-checklist.md. Never claim full release on partial results.
- Require independent review. Leave publishing, destructive database changes, enabling calibrated decisions and deployment to an explicitly authorized step.
- Search for existing implementations and callers before adding code. Explain why any new dependency, service, abstraction or agent is needed. Remove superseded paths after checking runtime registration, evaluation and test consumers.
- Keep each change focused. Update existing documentation, leave reproducible logs and build outputs untracked, and inspect the complete diff for duplication and unintended changes. Report which behavior was verified and which checks remain open.
