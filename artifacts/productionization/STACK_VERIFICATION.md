# Historical isolated stack verification

Recorded at 2026-12-28T18:50:35Z from final verification on Compose project pmprodcheck.
Revision `fbe5d1d7c3116ece6ed400620f1bd2971b55f4cc`.

- Enabled verifier scopes: 8/8 passed.
- WP03 security suite: 2 passed, 0 failed.
- Standalone security suite: 10 passed, 0 failed.
- WP06 review integration suite: 4 passed, 0 failed.
- WP08 receiving/invoicing integration suite: 4 passed, 0 failed.
- Browser accessibility scans: no violations in the recorded Copilot/report scope.
- Evidence files: artifacts/verify/*/test-results.json.

This is local synthetic-stack evidence. It does not provide provider, external holdout, real-user, hosted CI, Neptune, staging, or deployment evidence.

The current standalone security transcript is newer and records 3 failed and 7 passed tests. This historical 2-test WP03 result must not be treated as a current security pass until the latest failures are rerun successfully.
