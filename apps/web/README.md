# PharmaMatch AI web

Run [the WP01 stack](../../docs/plan/13-wp01-handoff.md) for sign-in, tenant switching, warehouses, settings, members, policies and audit backed by Go and PostgreSQL. The standalone instructions below cover the synthetic SQLite walkthrough.

The default development server opens the Vietnamese approvals queue. The **EN** control changes the interface to English. Only the language preference is stored in local storage.

## Run locally

Use Node 22.21 or a compatible newer Node release with Corepack. Run these commands in `apps/web`.

```powershell
corepack pnpm@9.15.9 install --frozen-lockfile
corepack pnpm@9.15.9 dev --port 3000
```

Open [Approvals](http://127.0.0.1:3000/approvals) or [Sign in](http://127.0.0.1:3000/login). The loopback simulation uses synthetic records and a local server database. Each browser profile has an isolated workspace. A fresh session on a workspace route starts as Linh with all demo roles. The account menu switches roles and organizations. **Sign out** clears the chosen identity. Members can only accept invitation codes in the originating browser workspace and organization. The code expires after 30 minutes and is consumed on use.

To run the production build as a local demo, run `corepack pnpm@9.15.9 build`, set `$env:PHARMAMATCH_DEMO = "1"`, and run `corepack pnpm@9.15.9 start --port 3000`. The compiled server disables simulation by default. Use the [OIDC adapter](api/identity.md) for the separate identity and warehouse integration. Never expose the simulation to a public network. Use only trusted synthetic files. No external provider, supplier, payment system or email service is contacted by the demo.

## Try one purchase

1. Choose Minh (Buyer) at sign-in and select Hanoi Pharmacy. Open [the purchase list](http://127.0.0.1:3000/documents/DOC-1002). Create a request and open it for sourcing.
2. Allocate 20 packs to OFF-1001. Check the total of 1,995,000 ₫ including tax, create a draft and submit it.
3. Switch to Lan (Approver). Review the submitted revision, approve it and simulate dispatch on the order.
4. As Nam (Warehouse), receive all 20 packs. Record a synthetic lot, a future expiry and the inspection result. Post the receipt and inspect the inventory movement.
5. As Mai (Finance), create an invoice for the same order and SKU at 95,000 ₫ per pack. Reconcile and accept. Return to Minh to close the order. Duy (Auditor) can inspect the event history.

The [browser test](tests/lifecycle.spec.ts) performs this sequence from a fresh context. For review, open [the conflicted row](http://127.0.0.1:3000/documents/DOC-1001/review?row=3) as Hoa. For a new upload, choose Lotus Pharma and the [sample quote](examples/quote.csv). The upload dialog also offers a blank template.

## Checks

Run each command in order from `apps/web`. The browser suite expects Chrome and starts a temporary production server on port 3147. Set `PM_BROWSER=chromium` for a separately installed Playwright Chromium build. Leave port 3147 free unless using `PM_TEST_URL` for a running loopback test instance.

```powershell
corepack pnpm@9.15.9 lint
corepack pnpm@9.15.9 typecheck
corepack pnpm@9.15.9 test
corepack pnpm@9.15.9 build
corepack pnpm@9.15.9 test:e2e
$env:PM_IDENTITY_BUILD_TEST = "1"
corepack pnpm@9.15.9 exec vitest run tests/identity.test.ts
Remove-Item Env:PM_IDENTITY_BUILD_TEST
```

`pnpm generate` regenerates the local workspace types from [OpenAPI](api/openapi.yaml). Browser captures go into `artifacts/frontend` at the repository root. No screenshots are automatically promoted to an approved baseline. [Design references](../../docs/design/references.md) and the [frontend handoff](../../docs/plan/12-frontend-handoff.md) describe the evidence and outstanding work.
