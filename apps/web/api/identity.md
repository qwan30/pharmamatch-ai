# WP01 browser identity and warehouse integration

Service mode connects the Next.js backend for frontend to an OpenID Connect issuer and the planned Go Core warehouse endpoints. The local SQLite simulator is excluded from this path. This checkout contains the browser adapter and a loopback test fixture. Running Keycloak, Go, PostgreSQL, and the WP01 evidence gate remains separate integration work.

## Configuration

Keep all configuration on the server. Register the exact callback URL `<PHARMAMATCH_ORIGIN>/api/auth/callback` at the issuer. Enable Authorization Code with S256 PKCE, the openid and profile scopes, and an audience accepted by Core. Public clients use no secret. Confidential clients use HTTP Basic authentication. The discovery, authorization, token, JWKS, and optional revocation endpoints must share the issuer origin.

| Variable                         | Example or meaning                                                   |
| -------------------------------- | -------------------------------------------------------------------- |
| `PHARMAMATCH_AUTH`               | `oidc` selects this adapter. An unknown nonempty value fails closed. |
| `PHARMAMATCH_DEMO`               | `0` disables local simulation. Service mode rejects `1`.             |
| `PHARMAMATCH_ORIGIN`             | `http://127.0.0.1:3147` for a local browser                          |
| `PHARMAMATCH_CORE_ORIGIN`        | `http://127.0.0.1:8081` without a path                               |
| `PHARMAMATCH_OIDC_ISSUER`        | `http://127.0.0.1:8080/realms/pharmamatch`                           |
| `PHARMAMATCH_OIDC_CLIENT_ID`     | Registered web client ID                                             |
| `PHARMAMATCH_OIDC_CLIENT_SECRET` | Optional secret loaded from a server secret store                    |

These addresses are illustrative. HTTP is limited to loopback. An HTTPS browser origin requires HTTPS services. The host and port must match the configured origin. Route requests through a trusted proxy that preserves the original host and protocol.

## Browser flow

1. Visit `/login` and select **Sign in with SSO**. The server stores the verifier, state, and nonce with a five-minute expiry. The browser holds only the opaque flow cookie.
2. The callback consumes the flow once, checks the signed ID token through the issuer keys and starts a one-hour session. A failed callback returns to `/login?error=oidc` with no token or provider details.
3. The organization picker shows active memberships returned by Core. Selection rotates the HttpOnly, SameSite=Lax session cookie and the browser CSRF value. HTTPS uses Secure host-only cookies.
4. The selected organization opens the warehouse list. Admins can create, edit or archive warehouses. Other authorized members see the list. The client receives no provider tokens. Requests recheck the Core profile and active membership. A denied Core session is removed, including on a failed write.
5. Sign out removes local credentials and attempts token revocation when the issuer supports it. The issuer may maintain its own SSO session.

The session registry is process-local, capped at 256 pending flows and 256 active sessions. Restarting the process signs users out. Use one Next server for this adapter. A shared encrypted store, distributed request serialization, infrastructure rate limits, operational audit and production infrastructure verification remain deployment work. Provider access tokens refresh shortly before expiry when a refresh token is available.

## Proposed Core wire contract

The WP01 endpoint names come from the project specification. The following concrete fields are integration assumptions pending the upstream Core OpenAPI definitions. Browser-supplied roles, credentials and tenant overrides are never forwarded. Core must validate the token and membership on every endpoint, enforce tenant isolation, authorize each read and write, store the audit trail and perform transactional idempotency and version checks.

Each request carries a server-generated `X-Request-Id` and bearer token. Warehouse calls also carry `X-Organization-Id` from the server-side selected membership. IDs are UUIDs. A warehouse contains `id`, `code`, `name`, `location`, `active` and positive integer `version`.

| Request under `/api/v1`           | Expected behavior                                                                                                                                      |
| --------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `GET /me`                         | Return `data.actor` with `id` and `name`, and `data.memberships[]` with organization `id`, `name`, `active` and `roles[]` using the browser role enum. |
| `POST /organizations/{id}/select` | Accept an empty JSON object, return `data.id` equal to the selected organization UUID.                                                                 |
| `GET /warehouses`                 | Return the full authorized array in `data` and positive integer `meta.version`.                                                                        |
| `POST /warehouses`                | Accept the four editable fields and return the saved warehouse in `data`.                                                                              |
| `PATCH /warehouses/{id}`          | Accept the four editable fields with a quoted warehouse revision in `If-Match`. Return the saved warehouse in `data`.                                  |

The browser submits `settings.warehouse` with `id` and the saved row `version` on edits. The adapter turns the row version into the Core precondition. Writes carry the browser's bounded `Idempotency-Key` through the adapter. Core must replay identical operations and reject conflicting reuse, including changes to the precondition. The adapter refreshes the authorized list after writes. A missing, invalid or revoked selected membership ends the session. Core errors are mapped to short local messages.

## Checks

From `apps/web`, run the fixture suite using the pinned package manager.

```powershell
corepack pnpm@9.15.9 exec vitest run tests/identity.test.ts
```

For the compiled route and Chrome journey, build first, then use a separate loopback port chosen by the fixture.

```powershell
corepack pnpm@9.15.9 build
$env:PM_IDENTITY_BUILD_TEST = "1"
corepack pnpm@9.15.9 exec vitest run tests/identity.test.ts
Remove-Item Env:PM_IDENTITY_BUILD_TEST
```

The test issuer signs ephemeral ID tokens and checks PKCE. The test Core validates request propagation and simulates membership revocation. These results cover the browser adapter only.
