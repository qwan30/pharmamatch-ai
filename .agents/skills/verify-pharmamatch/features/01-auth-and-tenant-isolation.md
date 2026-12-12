# Sign in and work in the right pharmacy

Run `pnpm --dir .agents/skills/verify-pharmamatch verify auth-and-tenant-isolation --scope wp01-foundation` from the repository root after seeding both local tenants.

1. As Buyer, sign in with Keycloak, select Hanoi, switch to Saigon and navigate Back. Verify the previous warehouse never appears and no management action is offered.
2. As a manager in Hanoi, edit the warehouse, reload and check the persisted version. Compare a foreign and unknown warehouse ID through the API. Confirm the Saigon row through its administrator.
3. In a separate administrator session, revoke the manager. Save another valid edit as the manager. Check the 403, session clearing, unchanged warehouse and both audit events. Restore access with the other administrator for repeatability.
4. Verify the reused pgx connection, concurrent writes, accessibility, console and database evidence. Never store raw credentials, cookies or token exchange responses in artifacts.
5. In a separate test pharmacy create a warehouse, update organization defaults, grant a registered user access and activate a policy. Reload and verify the warehouse, limits and active policy persisted.

Read the pending work in [the release ledger](../../../../docs/release-checklist.md). Full, disabled or mismatched feature scopes must fail.
