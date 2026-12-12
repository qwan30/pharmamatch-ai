# PharmaMatch AI | Second readiness review

13 December 2026 | [First review](./09-plan-review.md) | [WP01 instructions](./11-wp01-implementation-instructions.md)

**Proceed with WP01 preparation. Hold the first WP01 pull request.** The foundation has a workable scope and an independently testable first flow. Start with the tenant test corrections and CI checks in the [handoff](./11-wp01-implementation-instructions.md). Reconcile the open findings in [Loop A](./05-verification-and-recheck-loop.md#L48-L55) before formal sign-off. Keep deployment and calibrated automation disabled.

The local results in [audit 08](./08-verification-audit-report.md#L119-L123) are reproducible. Its conclusion that all 13 issues are closed goes further than the evidence. The release validator accepted a different model, policy, index and dataset for the same commit. Separately, CI currently fails when a valid evaluation runner appears. These are independent defects. Fixing one will leave the other in place.

## What can move forward

| Decision | Evidence and next action |
|---|---|
| Local foundation work | The WP01 fixture selected contracts, Go, Python, web and integration. Gate 2 passed with the partial verification skill. Correct the test fixture in R1 and make these jobs runnable in the first implementation change. |
| First WP01 PR | **Hold.** The [planning exit rule](./00-master-executive-plan.md#L136-L140) requires a successful hosted run on the revised baseline. GitHub still showed [f6946e0](https://github.com/qwan30/pharmamatch-ai/commit/f6946e0ad7d161419e3b726228bdc531da5471e8), [failed CI](https://github.com/qwan30/pharmamatch-ai/actions/runs/48997494072) and no effective protection on main. Check the new SHA and [solo or team policy](./06-cicd-and-devops-blueprint.md#L172-L183) before opening the application PR. |
| WP01 completion | Requires actual PostgreSQL 16 and pgx, OIDC, integration and browser evidence. No application exists yet. An embedded SQL probe and CI fixtures cannot certify completion. |
| Subsequent packages and release | Fix the remaining scope dependencies before their respective packages. Keep R4 through R7 as explicit release blockers. Require a new review of those controls before using them. |

## Recheck of all 13 findings

| ID | Result | Evidence or remaining work |
|---|---|---|
| H1 | Local fix verified, hosted pending | All 81 external action references use full SHAs. All 17 distinct pins matched the advertised Git tags, including [Trivy v0.36.0](../../.github/workflows/ci.yml#L206-L220). Confirm the security job on the revised SHA, then prove both dependency scanners run once lockfiles exist. |
| H2 | Partial | The [package and release gates](./03-work-packages-execution-roadmap.md#L726-L737), split [AT-15](./03-work-packages-execution-roadmap.md#L97) and [Journey 8](./04-ui-ux-design-and-feature-map.md#L637-L642) now distinguish partial evidence. R1 and R2 cover remaining scope errors. |
| H3 | Plan corrected | The [transaction setup](./02-poteto-agentic-architecture.md#L144) returned the expected tenant identities in the local probe. The WP01 test must repeat it using the real driver. |
| H4 | SQL corrected, model needs one change | [Heartbeat and completion](./03-work-packages-execution-roadmap.md#L278) check a locked row against live time. The [model](./05-verification-and-recheck-loop.md#L214-L220) still permits equality in its clock comparison. Use `commitClock < leaseUntil` and derive validity at the transition. At equal times, the SQL predicate rejects and the model's `<=` comparison succeeds. Test this boundary in WP03. |
| H5 | Partial | A different SHA or one unauthorized write with calibration off blocked both validation paths. Same-SHA configuration drift passed. See R4 and R6. |
| H6 | Partial | The actual tag check rejected `milestone/ai-core`, `v0.5.0-ai-core` and `v1.0.0-rc1`, and accepted `v1.0.0`. Production compares ten rendered images. R6 and R7 cover the upstream evidence. |
| M1 | Plan corrected | [WP03](./03-work-packages-execution-roadmap.md#L278-L288) separates the connected orchestrator from the isolated scanner and asks for successful and rejected uploads. Execution remains due in WP03. |
| M2 | Partial | The calibrated path has its own bound and checks three overlap axes. The evidence schema still lacks a verified independent sample count. See R5. |
| M3 | Partial | Data alone stayed inactive. Activation, deletion and scope selection still have gaps in R2 and R3. |
| M4 | Partial | Removing the AT-15 mapping failed Gate 4. A one-byte spec failed Gate 6. [Hash mismatch handling](./05-verification-and-recheck-loop.md#L451-L460) now checks the response and draft state. See R8 for checksum coverage and Windows checkouts. |
| M5 | Main demo corrected | [Steps 2, 4, 5 and 8](./07-career-portfolio-execution-playbook.md#L151-L157) separate draft creation, submission and approval, and allow time for recovery. Label [Gate A](./07-career-portfolio-execution-playbook.md#L319) as partial AT-01 evidence because its document and PO checks depend on later packages. |
| M6 | Policy corrected, enforcement pending | [CODEOWNERS](../../.github/CODEOWNERS#L1-L7) explains solo review. Read-only GitHub checks returned `protected=false`, no required checks and an empty effective rules list for main. |
| L1 | Corrected | The [executive plan](./00-master-executive-plan.md#L11) distinguishes the role from portfolio choices. The [playbook](./07-career-portfolio-execution-playbook.md#L73-L76) calls for measured evidence. |

## Findings by decision point

### R1 | High | WP01 can pass a denial test for the wrong reason

[Journey 1](./04-ui-ux-design-and-feature-map.md#L484-L495) calls a warehouse detail GET that the [endpoint registry](../spec%20(5).md#L1193-L1202) does not define. It also switches to B before revoking A and gives a Buyer no explicit permission to manage warehouses. A missing route can return 404 and an unprivileged Buyer can receive 403 before revocation.

Use the real list and PATCH endpoints. Prove a permitted edit on A, reject a B edit while A is active, reselect A after switching, prove the edit still works and have a second administrator revoke A. Repeat with a fresh key and current version. Verify unchanged state, cache invalidation and audit evidence. Keep the unprivileged Buyer as a separate negative control.

### R2 | High | The default full journey still reaches future packages

The [CLI defaults to full](./04-ui-ux-design-and-feature-map.md#L450-L453). The [factory](../../.github/workflows/verification-factory.yml#L165-L173) sends a named journey without its scope even when only WP01 is ready. Resolve both named and enabled runs from one explicit scope map. Require the full run to fail if any required check remains pending.

| Call site | Dependency still missing | First meaningful check and later closeout |
|---|---|---|
| [WP02](./03-work-packages-execution-roadmap.md#L234-L245) requires all CAT-01 to CAT-08 | [CAT-06](../spec%20(5).md#L523-L530) needs [WP05 indexing](./03-work-packages-execution-roadmap.md#L347-L354). [Journey 2](./04-ui-ux-design-and-feature-map.md#L508-L521) also expects historical POs. | Test catalog CRUD, identifier conflicts and import resume in WP02. Add index checks in WP05 and PO history in WP07. |
| [WP04](./03-work-packages-execution-roadmap.md#L303-L307) excludes matching | [Journey 3](./04-ui-ux-design-and-feature-map.md#L528-L536) expects normalization and matching after extraction. | Verify through validation in WP04. Exercise matching in WP05. |
| [WP06](./03-work-packages-execution-roadmap.md#L424-L425) runs the entire review journey | [Journey 4](./04-ui-ux-design-and-feature-map.md#L568-L569) expects draft invalidation. [WP07](./03-work-packages-execution-roadmap.md#L445-L447) owns the purchase drafts. | Verify review and quote application in WP06. Test draft invalidation in WP07. |

### R3 | High | Gate 2 fails as the evaluation suite becomes usable

The [draft test](../../scripts/ci/verify_plan_and_cicd.py#L554-L603) uses the current tree and expects all readiness flags to be false. Draft conversion suppresses scheduled jobs while the underlying capabilities remain present. Adding the smoke configuration, runner, data and Make target produced this error.

```text
preflight.py --github-output missing expected entry 'has_eval_smoke=false'
```

In an isolated in-memory experiment, comparing the three capability flags to normal discovery on the same tree while retaining the checks for disabled jobs gave these results.

| Fixture | Current Gate 2 | Revised assertion only |
|---|---|---|
| WP01 partial runner | PASS | PASS |
| Smoke evaluation active | FAIL | PASS |
| Full readiness flags present | FAIL | PASS |

Also fix [runner detection](../../scripts/ci/preflight.py#L119-L175) and [manifest handling](../../scripts/ci/preflight.py#L221-L249). Removing `run_eval.py` while retaining `metrics.py` still selected smoke. Deleting the partial manifest while leaving eight cards switched the scope from `enabled` to `all`. Require the declared entry point, a valid manifest and explicit enabled names and scopes. Exercise both deletion cases in regression tests.

### R4 | High | Evaluation and deployment agree on the commit alone

The [evaluation job](../../.github/workflows/evaluation.yml#L122-L131) marked `baseline-exact` with real/test/all as release eligible even with the candidate flag off. The empty repository still stopped execution. [Deployment](../../.github/workflows/deploy.yml#L152-L159) passes only the expected commit to the evidence check. [Embedded evidence](../../scripts/ci/release_gate.py#L464-L470) receives the same limited check.

Using the supplied [sample](../../scripts/ci/release_gate.py#L584-L634) and the workflow arguments, both `validate-eval` and `validate-manifest` returned exit 0 and `PASS` separately for each of these changes.

- Replace the model mapping, policy, index generation and dataset hash while retaining the commit.
- Set policy and index to JSON null. The [string conversion](../../scripts/ci/release_gate.py#L148-L169) treats them as nonempty.
- Set OCR character error rate to -1 and retrieval recall to 1.3. Both clear the [one-sided checks](../../scripts/ci/release_gate.py#L199-L207).

Freeze a candidate configuration independently of the evaluation output. Compare its model mapping, policy, index, dataset, configuration and calibration flag at evaluation, staging and promotion. Reject malformed types and impossible measurements. Keep baseline comparisons separate from release authorization.

### R5 | High | Raw decisions can overstate independent evidence

With 600 correct calibrated rows and an extra field declaring only 10 independent units, the [validator](../../scripts/ci/release_gate.py#L246-L278) ignored the field and returned `allow_calibrated_auto=true` and a lower bound of `0.99502`. The supplied schema has no way to verify those units. Ten independent zero-error observations give `0.05^(1/10) = 0.741134`. This was a synthetic counterexample.

Freeze the sampling rule before tuning. Derive the independent decision count and errors from the frozen group assignments, retain the grouped interval, and block calibrated activation when independence cannot be verified. Follow the [existing statistical rule](./05-verification-and-recheck-loop.md#L567-L573).

### R6 | High | A run ID and readiness flags do not establish a release verdict

[Manual IDs](../../.github/workflows/deploy.yml#L93-L136) pass a numeric check. The [automatic selector](../../scripts/ci/release_gate.py#L538-L553) chose a newer successful scheduled stub fixture over a successful candidate run for the same SHA. The [real artifact upload](../../.github/workflows/evaluation.yml#L249-L256) also runs on failure. An absent artifact can stop deployment, but the selector cannot identify the correct producer.

Verify the repository, workflow, SHA, successful job and expected artifact for automatic and manual selection. Record the artifact ID and digest from the [GitHub run](https://docs.github.com/en/rest/actions/workflow-runs#get-a-workflow-run) and [artifact metadata](https://docs.github.com/en/rest/actions/artifacts#list-workflow-run-artifacts). Publish promotion evidence only after a successful release check.

Separately, [strict preflight](../../scripts/ci/preflight.py#L281-L299) exited 0 on a structural fixture with one lockfile, one enabled feature, eight cards, `full_ready=true` and `AT-15 pending_wp`. Gate 2 then failed for R3. After the proposed R3 correction both checks passed in isolation. Require all relevant locks and actual same-SHA results for all 40 scenarios and eight journeys with zero pending before promotion. No cloud deployment was attempted.

### R7 | High | Staging can certify different images from the ones it tested

[Staging](../../.github/workflows/deploy.yml#L381-L406) applies the overlay and builds the manifest from digest files after smoke. [Production](../../.github/workflows/deploy.yml#L510-L519) compares the rendered file. With ten valid digest files and a synthetic staging render still using `worker-ocr:previous`, manifest validation returned `PASS` and the rendered comparison returned `BLOCK`.

Build an expected image map before applying anything. Render staging once, verify all ten images, apply those exact bytes, check rollout and smoke, then issue the verified staging manifest. Keep the production comparison.

### R8 | Medium | The checksum guard needs a stable checkout and exact file list

On this Windows machine, Git uses `core.autocrlf=true`. Exporting the indexed originals with that setting reproduced three SHA mismatches. A temporary checkout with `core.autocrlf=false` passed all four. Pin LF for the three Markdown inputs in repository attributes and preserve the image as binary. Test fresh Windows and Linux checkouts against the existing hashes.

[Gate 6](../../scripts/ci/verify_plan_and_cicd.py#L1149-L1179) counts entries. In a disposable copy, repeating the design entry in place of the spec yielded `PASS` with only three unique verified files and a one-byte spec. Require exactly the four distinct original paths and reject duplicates. Keep checksum changes independently reviewable.

## Evidence and limits

- Reviewed the working tree over `f6946e0` before adding these two reports. Open Code Review delegation selected eight files, covering CODEOWNERS, four workflows and three Python scripts. Total selected 8, reviewed 8, skipped 0, coverage 100%. I also checked the eleven Markdown files and checksum manifest directly.
- `python scripts/ci/verify_plan_and_cicd.py` returned `Overall: PASS (7/7 passed)`. The release self-test passed 12 cases. Normal preflight exited 0. Strict mode correctly exited 1 on the current repository with ten missing prerequisites. Git Bash accepted all 45 workflow run blocks. Gitleaks found no matches. OSV-Scanner found no package sources to assess.
- The embedded PostgreSQL 17.5 probe returned `[], [A], [], [B], []` on a reused connection. After a lease expired, transaction time still passed and live time rejected it. Docker's engine was unreachable, so PostgreSQL 16 with pgx remains unverified. I checked the model's equality boundary without running TLC.
- The fixture runs used temporary copies, synthetic measurements and selected workflow steps. No provider, cluster, hosted rerun, push, ruleset change or application implementation was part of this review.
