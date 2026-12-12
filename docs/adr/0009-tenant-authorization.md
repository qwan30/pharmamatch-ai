# ADR-0009 | Request authorization

The server owns browser sessions and the selected organization. Core checks signed access tokens, exact issuer and audience, and current database permissions. A selection made through the identity adapter never changes a user's privileges. Global identity bootstrap operates through narrowly granted functions. Business SQL runs under a restricted role inside a tenant transaction. The role and tenant setting expire with the transaction.

Use PostgreSQL as the source of membership truth on every request. Never use a cached role to authorize a write. Serialize conflicting idempotency keys within the mutation transaction. Only record allowed fields in the audit trail. Keep workload tokens audience-specific and separate from browser tokens.

See [PostgreSQL row security](https://www.postgresql.org/docs/16/ddl-rowsecurity.html), [transaction-local settings](https://www.postgresql.org/docs/16/functions-admin.html#FUNCTIONS-ADMIN-SET) and [Keycloak issuer configuration](https://www.keycloak.org/server/hostname).
