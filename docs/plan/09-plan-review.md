# PharmaMatch AI implementation readiness review

12 December 2026 | Review of the plan before WP01 | [Previous audit](./08-verification-audit-report.md)

**Revise the WP01 handoff before starting implementation.** Keep the full release scope. Restore the required GitHub Actions check first. Then give WP01 an acceptance test it can run without future features, and correct the tenant transaction example before it reaches the Go repositories.

The review found **13 issues** (6 high, 6 medium, 1 low). All 40 acceptance scenarios appear in the plan. The main gaps are when they can run and which failures actually stop a release.

| Decision point | Resolve first | Evidence to request |
|---|---|---|
| Before the first WP01 pull request | H1, M6 | A successful hosted security job and an eligible independent approver |
| Before WP01 sign-off | H2, H3, M4 | A runnable foundation test, transaction isolation results and a reproducible planning baseline |
| Before committing the worker protocol | H4, M1 | Expired lease rejection and a successful isolated file scan |
| Before tuning or publishing a benchmark | H5, M2, M3 | Frozen groups, results by decision path and tests of failed release conditions |
| Before the first milestone tag or recording | H6, M5, L1 | A tag that cannot deploy, a verified release manifest for deployments and an accurate demo |

## What holds up

- **Scope.** I compared the [specification](../spec%20(5).md#L1835-L1854) with the [roadmap](./03-work-packages-execution-roadmap.md#L79-L122). The package descriptions name all 66 tables, 147 public method and path pairs and 13 internal endpoints. I expanded combined HTTP methods and ignored example query strings. These counts measure coverage in writing.
- **User journeys.** The [route map](./04-ui-ux-design-and-feature-map.md#L302-L327) includes all 37 paths in the specification. The [eight journeys](./04-ui-ux-design-and-feature-map.md#L458-L471) cover 38 distinct scenarios. Broker loss (AT-32) and restore (AT-37) have separate infrastructure tests planned. I recalculated the [Approve button](./04-ui-ux-design-and-feature-map.md#L199-L200) contrast at 5.44 to 1, consistent with the [design contract](../design%20(2).md#L76-L78).
- **Business rules.** Keep Go in charge of writes, recheck SKU revisions against SQL and require evidence before correcting a conflict. The [demo fixture](./07-career-portfolio-execution-playbook.md#L140-L155) balances. Twenty packs at 95,000 VND plus 5% give 1,995,000 VND. Receipts of 12 and 8 packs at 100 units each add 2,000 units.

## High priority

### H1. Hosted CI failed before the security scan started

On `f6946e0`, the [hosted plan validator](https://github.com/qwan30/pharmamatch-ai/actions/runs/48997494072/job/150706137772) passed all seven checks. The [security job](https://github.com/qwan30/pharmamatch-ai/actions/runs/48997494072/job/150706137828) failed during setup because GitHub could not resolve `aquasecurity/trivy-action@0.28.0`. The required [ci-verdict](https://github.com/qwan30/pharmamatch-ai/actions/runs/48997494072/job/150706234616) failed. This was an action resolution failure. The job produced no scan verdict.

The [blueprint](./06-cicd-and-devops-blueprint.md#L9-L17) describes the action references as verified. Both [CI](../../.github/workflows/ci.yml#L209-L217) and [deployment](../../.github/workflows/deploy.yml#L198-L205) use this reference. The lockfile condition did not prevent setup failure. Resolve an [upstream release](https://github.com/aquasecurity/trivy-action/releases) to a reviewed full commit SHA in both workflows. Require a successful hosted run for the same revision before claiming green CI. Check the scanner itself on a fixture with a lockfile.

### H2. A package can require its own successors to pass

[Roadmap §4](./03-work-packages-execution-roadmap.md#L718-L725) starts with “No Work Package or final release” and then requires all 12 packages. Even if the heading limits this to release, the individual prompts still create circular requirements. [WP01 must merge first](./03-work-packages-execution-roadmap.md#L69-L73). Its [exit command](./03-work-packages-execution-roadmap.md#L182-L191) runs a journey that opens records [outside WP01’s scope](./03-work-packages-execution-roadmap.md#L154-L155).

**Change the roadmap** to distinguish the package's own evidence from the first full integration run. Keep every incomplete scenario visible until that run passes.

| Current requirement | What is missing then | Proposed evidence and timing |
|---|---|---|
| WP01 runs [tenant isolation](./04-ui-ux-design-and-feature-map.md#L477-L495) | Documents, SKUs, POs, review tasks and Copilot proposals | Test tenant-scoped warehouses, membership revocation and idempotency in WP01. Add resource checks as modules land. Run the full revocation journey after WP09 and repeat after WP10. |
| WP06 requires [all three AT-15 writes](./03-work-packages-execution-roadmap.md#L392-L426) | WP06 excludes purchase and invoice code. [WP07](./03-work-packages-execution-roadmap.md#L439-L445) and [WP08](./03-work-packages-execution-roadmap.md#L486-L492) own those tables and depend on WP06. | Prove quote application and wrong-type rejection in WP06. Add purchase requests in WP07 and invoice drafts in WP08. Close AT-15 after a replay creates no duplicate records. |
| [WP09](./03-work-packages-execution-roadmap.md#L564) runs [journey 8](./04-ui-ux-design-and-feature-map.md#L630-L644) | Exports arrive in WP10. WP11 starts early but has no guaranteed evaluation handoff before WP09. | Test proposal safety in WP09. Run the whole journey when exports and a real versioned evaluation result exist. Reserve AT-38 sign-off for WP11. |

The release check should fail if any required scenario is still pending. This preserves the [single full release](./00-master-executive-plan.md#L28-L29) and gives the first pull request a reachable finish line.

### H3. The tenant context statement fails before a query can run

[Architecture line 144](./02-poteto-agentic-architecture.md#L144) specifies `SET LOCAL app.current_tenant_id = $1`. Binding a tenant UUID produced `42601 syntax error at or near "$1"` in embedded PostgreSQL. The application would fail at transaction setup. I observed no data disclosure.

Use `SELECT set_config('app.current_tenant_id', $1, true)` inside the transaction, with the tenant from verified membership. Keep the [existing fail-closed policy](./02-poteto-agentic-architecture.md#L228). With two rows and a non-owner role, one connection returned **0, 1, 0, 1, 0** visible rows for unset, A, after commit, B, after rollback. Each tenant saw only its own row. Repeat with the pinned PostgreSQL 16 service and pgx connection reuse in WP01. See [PostgreSQL transaction-local settings](https://www.postgresql.org/docs/16/functions-admin.html#FUNCTIONS-ADMIN-SET).

### H4. A worker can write after its lease expires

The proposed [commit predicate](./02-poteto-agentic-architecture.md#L145) uses `lease_until > now()`. PostgreSQL [fixes now() at transaction start](https://www.postgresql.org/docs/16/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT). I began a transaction, created a 100 ms lease, waited 230 ms and attempted the update before reassignment. With the same worker, state and token, `now()` updated one row and `clock_timestamp()` updated zero.

Lock the job first, then compare lease expiry with current database time alongside owner, run, input and fence checks. Apply the rule to renewal and completion. Extend [AT-32](../spec%20(5).md#L1115-L1118) to require a 409 and no output, next job or outbox write even when the reconciler has yet to advance the token. The [formal sketch](./05-verification-and-recheck-loop.md#L214-L218) checks success and token equality only. Record lease validity at the successful transition so that this case fails the model too.

### H5. Disabling calibrated matching cannot clear unrelated failures

[Loop B, stage 7](./05-verification-and-recheck-loop.md#L69) allows “All 17 M09 metrics meet release targets” **or** calibrated auto stays off. Read literally, one unauthorized Copilot write with automation off satisfies that rule. [Metric 17](./05-verification-and-recheck-loop.md#L540-L548) explicitly blocks that release.

The [release specification](../spec%20(5).md#L1734-L1738) also calls for real-model evidence. The [evaluation workflow](../../.github/workflows/evaluation.yml#L84-L111) accepts real mode with a smoke suite on validation. The [deployment checks](../../.github/workflows/deploy.yml#L75-L91) consume no evaluation result. In a disposable copy with only the five expected application paths populated by placeholders, readiness returned `strict_release_ok: true` and `Overall: PASS (7/7 passed)` with both `has_eval` and `has_e2e` false. This proves the limit of the readiness check. Later build steps could still fail.

**Require a result tied to the candidate commit, models, policy, index and dataset.** Exercise these cases before enabling promotion.

| Test input | Expected verdict |
|---|---|
| Missing, stale, stub-only or validation-only evidence for a required release capability | Block promotion |
| Unauthorized write, critical evidence failure or failed mandatory component gate | Block the affected release even with calibrated matching off |
| Only calibrated precision evidence is insufficient, all other gates and exact matching pass | Permit verified exact matching and review, keep calibrated matching off and publish the gap |
| Coverage below the advisory target | Investigate and report without relaxing identity checks |

### H6. A portfolio tag can start deployment, and manual promotion loses the service mapping

[Gate B](./07-career-portfolio-execution-playbook.md#L302-L305) recommends `v0.5.0-ai-core`. It matches the [deployment filter](../../.github/workflows/deploy.yml#L3-L23) `v*.*.*` under [GitHub's tag matching rules](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#filter-pattern-cheat-sheet). A push can reach the [production-demo job](../../.github/workflows/deploy.yml#L309-L317) after staging, subject to environment protections. Use a milestone tag such as `milestone/ai-core` and reserve deployment tags for approved release candidates.

The [blueprint](./06-cicd-and-devops-blueprint.md#L116-L119) promises staging-verified images. A correctly shaped digest sets `skip_build=true` and permits skipped staging. I ran the [image substitution loop](../../.github/workflows/deploy.yml#L371-L379) with a recording stand-in for Kustomize. It produced **10 service references with 1 digest**. The input cannot identify ten separately built images or demonstrate that staging tested them.

Promote a verified staging manifest containing the commit, each service's repository and digest, provenance, smoke result and H5 evidence. Reject missing, extra or substituted entries before migration. Compare the rendered production images with the staging manifest, service by service.

## Medium priority

### M1. Specify which process has no network

[WP03](./03-work-packages-execution-roadmap.md#L267-L277) gives `worker-scan` zero outbound network. The [worker topology](./02-poteto-agentic-architecture.md#L183-L190) requires broker, storage and Core calls. Applying the restriction to the entire worker prevents it from claiming and completing scans. Give the worker only the required internal connections. Pass the file to a separate [network-isolated scanner](../spec%20(5).md#L1581-L1584) without credentials. Test a valid upload through completion and a rejected fixture with zero parser or model invocations.

### M2. Measure the incremental risk of calibrated matches

[Metric 9](./05-verification-and-recheck-loop.md#L540) pools all automatic decisions. I reproduced the [minimum sample sizes](./05-verification-and-recheck-loop.md#L554-L568) of 598, 947 and 1,258 for zero, one and two errors. The denominator still matters. With 590 perfect exact and 10 perfect calibrated decisions, the pooled one-sided lower bound is **99.502%**. The calibrated subset alone yields **74.113%**, assuming independence in both cases. I used `0.05^(1/n)` for this hypothetical zero-error example.

Keep the overall metric and require separate evidence for the path being enabled. Before tuning, freeze the sampling unit and check family, supplier and layout/template overlap separately. A [unique pair](./05-verification-and-recheck-loop.md#L515-L524) can still reuse one family with a different template. Include a failing fixture for that case and retain the [grouped uncertainty and fresh holdout rules](../spec%20(5).md#L1546).

### M3. Tie CI activation to runnable checks

[Preflight](../../scripts/ci/preflight.py#L59-L80) treats a dataset manifest alone as evaluation readiness. I added only a checksum file to the five-path fixture and got `has_eval=true` without an evaluation script or Makefile. Meanwhile [WP11 starts manifests in WP02](./03-work-packages-execution-roadmap.md#L625-L630). [CI](../../.github/workflows/ci.yml#L524-L531) can therefore request a smoke run before it exists.

Distinguish data present, smoke runnable and full evaluation ready. Assign the first real smoke target to the same change that enables it. Test each state, including deletion of a required runner after activation. Apply the same rule to [scheduled full journeys](../../.github/workflows/verification-factory.yml#L123-L158) when WP01 first creates the verification skill.

### M4. Narrow the audit claims to what the tests establish

The [audit](./08-verification-audit-report.md#L65-L86) records a local pass. In separate temporary checks, removing the AT-15 roadmap row left [gate 4](../../scripts/ci/verify_plan_and_cicd.py#L709-L743) green, and replacing the specification with one byte left [gate 6](../../scripts/ci/verify_plan_and_cicd.py#L855-L877) green. Gate 4 checks token presence across all Markdown. Gate 6 checks for nonempty files. Validate the authoritative mapping directly, exclude review reports from coverage, and compare original inputs with a trusted checksum list.

Also strengthen [IdempotencyHashStrictness](./05-verification-and-recheck-loop.md#L448-L461). A cached 201 pointing at a consumed draft satisfies the predicate even if the retry body changed. Model incoming and stored hashes, then require 409 and an unchanged draft on mismatch. Keep the existing integration check.

### M5. Rehearse the demo against real roles and timing

The [sequence diagram](./07-career-portfolio-execution-playbook.md#L169-L180) sends the Buyer straight to AI and combines confirmation and submission. Show the BFF and Core, end confirmation in `DRAFT`, then show a separate Buyer submit before independent approval. Verify a replay still leaves one draft and no submission as [AT-29 requires](../spec%20(5).md#L1900-L1902).

The [last scene](./07-career-portfolio-execution-playbook.md#L156) allows 55 seconds for a worker kill, recovery and several other checks. The [default lease](../spec%20(5).md#L1116-L1118) lasts 90 seconds and reconciliation runs every 30 seconds. Start the failure earlier and return to its trace, or show a labeled previous run. Record the final benchmark scene after WP11. Gate C can show validation results with the split clearly labeled.

### M6. The proposed approval rule needs a second eligible owner

The [ownership file](../../.github/CODEOWNERS#L1-L21) assigns every path to one account. The [proposed main branch rules](./06-cicd-and-devops-blueprint.md#L168-L175) require a code owner review. When that account authors a pull request, [GitHub prevents self-approval](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/approving-a-pull-request-with-required-reviews). Before enforcing the rule, assign another eligible reviewer to each governed path or document a solo review policy. Verify an owner-authored test pull request can satisfy the rule. This is a configuration risk conditional on enabling the proposed rules.

## Low priority

### L1. Separate job requirements from portfolio choices

The [master plan](./00-master-executive-plan.md#L11) presents the combined stack as Buymed infrastructure. [Buymed's Applied AI Engineer listing](https://vn.linkedin.com/jobs/view/applied-ai-engineer-at-buymed-4490873083) supports the [role alignment](./01-buymed-company-and-jd-alignment.md#L125-L135) and existing Go and Next.js integration. It lists Qdrant, Kubernetes and GCP among examples of desirable experience. Describe those as project choices. Lead the portfolio with one measured OCR-to-review example, its failure cases and the baseline comparison.

## Verification record

I reviewed all 10 original planning files, including the [index](./README.md#L9-L14), against the supplied specification, design, [reconstructed role description](../Buymed_Applied_AI_Engineer_JD.md#L3), four workflows and two CI scripts. Open Code Review's delegation preview excludes Markdown, so I reviewed the files directly. The reviewed baseline is [commit f6946e0](https://github.com/qwan30/pharmamatch-ai/commit/f6946e0ad7d161419e3b726228bdc531da5471e8). The ten source plans are 00 through 08 and README. This report is excluded from the coverage counts.

| Local check | Observed result |
|---|---|
| `python scripts/ci/verify_plan_and_cicd.py` | `Overall: PASS (7/7 passed)` |
| `python scripts/ci/preflight.py` | Exit 0, only `run_plan_ci_gate` active |
| `python scripts/ci/preflight.py --strict-release` | Expected exit 1, missing the three service manifests, Core OpenAPI and migrations |
| Gitleaks on the plan directory | No matches. OSV-Scanner found no package sources to assess. |

The SQL probes used PGlite 0.3.14 with PostgreSQL 17.5 because Docker was unavailable. Local workflow probes ran selected shell steps in temporary copies without contacting a registry or cluster. I inspected the [hosted CI run](https://github.com/qwan30/pharmamatch-ai/actions/runs/48997494072) separately. I did not run a deployment, evaluate live models or test an application. No application code existed at this revision.
