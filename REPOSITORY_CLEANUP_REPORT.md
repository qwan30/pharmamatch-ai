# PharmaMatch engineering audit and cleanup

Local review on 15 December 2026 · Synthetic data · Stub models · Calibrated automatic decisions disabled

**Decision — hold release.** The original UI total reconciles exactly. The isolated cleanup preserves the release lineage, integrates the bounded retrieval work and selected fixes, and closes several validation gaps. This is a local review candidate. No branch was published, merged, reset or removed. Original development worktrees remain independently editable.

## A. Git reconciliation

The common repository is `D:/projects/buymed-project/.git`. The remote refresh used `git fetch --no-prune --no-auto-maintenance origin`. The comparison point and merge base for every branch were `f6946e0ad7d161419e3b726228bdc531da5471e8`. The shared release is `7b6f0465d6af4c8f3583bc4927999d29d940c704`. Rows describe alternative endpoints. Adding them together would double count shared history. The last column measures commits beyond the release. Follow a branch link for per-path additions and deletions.

### Branches at discovery

| Ref | Tip | Ahead/behind main | Paths | Lines | Beyond release |
|---|---|---|---|---|---|
| [codex/data-pipeline-plan](D:/projects/pm-audit-20261215/codex_data-pipeline-plan.diff) | `f85334220ba54c70bc53f1b5888c180fda000092` | 11/0 | 357 | +92,544 / −554 | 0 |
| [codex/frontend](D:/projects/pm-audit-20261215/codex_frontend.diff) | `f6946e0ad7d161419e3b726228bdc531da5471e8` | 0/0 | 0 | +0 / −0 | 0 |
| [codex/pharmamatch-stage1](D:/projects/pm-audit-20261215/codex_pharmamatch-stage1.diff) | `7b6f0465d6af4c8f3583bc4927999d29d940c704` | 33/0 | 825 | +201,547 / −570 | 0 |
| [codex/pharmamatch-wp09](D:/projects/pm-audit-20261215/codex_pharmamatch-wp09.diff) | `bad3bc99215c2bf9c43a576e13a17cd81266e8a8` | 25/0 | 511 | +166,631 / −554 | 0 |
| [codex/pharmamatch-wp10](D:/projects/pm-audit-20261215/codex_pharmamatch-wp10.diff) | `4465bbd8476a536e4187e47a261d60d4d8bafe78` | 28/0 | 530 | +170,437 / −554 | 0 |
| [codex/pm-procurement-intelligence](D:/projects/pm-audit-20261215/codex_pm-procurement-intelligence.diff) | `846aea6ea3ad42fe3825ac16558f37800f6d317b` | 35/0 | 836 | +204,368 / −570 | 2 |
| [codex/pmgold](D:/projects/pm-audit-20261215/codex_pmgold.diff) | `f85334220ba54c70bc53f1b5888c180fda000092` | 11/0 | 357 | +92,544 / −554 | 0 |
| [codex/pmsource](D:/projects/pm-audit-20261215/codex_pmsource.diff) | `f85334220ba54c70bc53f1b5888c180fda000092` | 11/0 | 357 | +92,544 / −554 | 0 |
| [codex/pmwarehouse](D:/projects/pm-audit-20261215/codex_pmwarehouse.diff) | `f85334220ba54c70bc53f1b5888c180fda000092` | 11/0 | 357 | +92,544 / −554 | 0 |
| [codex/wp01-foundation](D:/projects/pm-audit-20261215/codex_wp01-foundation.diff) | `a873ab88f0051adb03b9e8edade8dd71237b7e24` | 4/0 | 230 | +40,925 / −547 | 0 |
| [codex/wp02-catalog](D:/projects/pm-audit-20261215/codex_wp02-catalog.diff) | `d3fe62ffe35a7e05a969902eb3a41a1f0e2ee384` | 6/0 | 287 | +59,870 / −547 | 0 |
| [feat/full-release-wp03-wp12](D:/projects/pm-audit-20261215/feat_full-release-wp03-wp12.diff) | `7b6f0465d6af4c8f3583bc4927999d29d940c704` | 33/0 | 825 | +201,547 / −570 | 0 |
| [main](D:/projects/pm-audit-20261215/main.diff) | `f6946e0ad7d161419e3b726228bdc531da5471e8` | 0/0 | 0 | +0 / −0 | 0 |
| [wip/main-workspace-snapshot](D:/projects/pm-audit-20261215/wip_main-workspace-snapshot.diff) | `361164685f20ecb46a545f8a35e09dcff4f978be` | 34/0 | 845 | +209,544 / −570 | 1 |
| [wip/stage1-snapshot](D:/projects/pm-audit-20261215/wip_stage1-snapshot.diff) | `b0b936ac89c7affd5ace9e55afb46a88a80d0a05` | 34/0 | 845 | +205,193 / −570 | 1 |
| [origin/codex/pm-procurement-intelligence](D:/projects/pm-audit-20261215/origin_codex_pm-procurement-intelligence.diff) | `846aea6ea3ad42fe3825ac16558f37800f6d317b` | 35/0 | 836 | +204,368 / −570 | 2 |
| [origin/dependabot/github_actions/actions/attest-build-provenance-4](D:/projects/pm-audit-20261215/origin_dependabot_github_actions_actions_attest-build-provenance-4.diff) | `90ec19fa2e068047f57397e7a92edb741b1d3eb3` | 1/0 | 1 | +1 / −1 | 1 |
| [origin/dependabot/github_actions/actions/download-artifact-8](D:/projects/pm-audit-20261215/origin_dependabot_github_actions_actions_download-artifact-8.diff) | `52d90f4cbe9805e8467cc95efb7417df91378e9d` | 1/0 | 1 | +2 / −2 | 1 |
| [origin/dependabot/github_actions/actions/setup-node-7](D:/projects/pm-audit-20261215/origin_dependabot_github_actions_actions_setup-node-7.diff) | `62daa49d6cbc86d30f821c23095572e131e1d8fc` | 1/0 | 2 | +3 / −3 | 1 |
| [origin/dependabot/github_actions/github-actions-minor-patch-d884b4a175](D:/projects/pm-audit-20261215/origin_dependabot_github_actions_github-actions-minor-patch-d884b4a175.diff) | `1edc078976eff2137872c02154bb4e9ccee7a8c4` | 1/0 | 2 | +2 / −2 | 1 |
| [origin/dependabot/github_actions/hashicorp/setup-terraform-4](D:/projects/pm-audit-20261215/origin_dependabot_github_actions_hashicorp_setup-terraform-4.diff) | `1822a6ce103fa898e3fc11f789b1ab6f2e158085` | 1/0 | 1 | +2 / −2 | 1 |
| [origin/feat/full-release-wp03-wp12](D:/projects/pm-audit-20261215/origin_feat_full-release-wp03-wp12.diff) | `7b6f0465d6af4c8f3583bc4927999d29d940c704` | 33/0 | 825 | +201,547 / −570 | 0 |
| [origin/main](D:/projects/pm-audit-20261215/origin_main.diff) | `f6946e0ad7d161419e3b726228bdc531da5471e8` | 0/0 | 0 | +0 / −0 | 0 |
| [origin/wip/main-workspace-snapshot](D:/projects/pm-audit-20261215/origin_wip_main-workspace-snapshot.diff) | `361164685f20ecb46a545f8a35e09dcff4f978be` | 34/0 | 845 | +209,544 / −570 | 1 |
| [origin/wip/stage1-snapshot](D:/projects/pm-audit-20261215/origin_wip_stage1-snapshot.diff) | `b0b936ac89c7affd5ace9e55afb46a88a80d0a05` | 34/0 | 845 | +205,193 / −570 | 1 |

The frontend pointer shares main. The foundation, catalog, WP09, WP10 and data branches are ancestors of the release, including the four pointers at `f853342`. The Stage 1 branch and the release pointer initially shared the release commit. The five Dependabot branches independently edit workflow dependencies. Preserve their separate CI reviews and run provenance checks before taking those updates. No stash, detached worktree, submodule, separate nested repository, staged delta, local-only branch commit outside the remotes or unreferenced development commit surfaced in discovery. Codex capture and checkpoint refs were included in the bundle.

### Live workspaces at the recovery checkpoint

| Location and inventory | Branch | HEAD | Modified | New | Ignored | Lines vs main incl. text additions |
|---|---|---|---|---|---|---|
| [D:/projects/buymed-project](D:/projects/pm-audit-20261215/0-status) | feat/full-release-wp03-wp12 | 7b6f0465d6af | 47 | 36 | 569821 | +209,604 / −570 |
| [C:/Users/NITRO/.codex/worktrees/pharmamatch-stage1/buymed-project](D:/projects/pm-audit-20261215/1-status) | codex/pharmamatch-stage1 | 7b6f0465d6af | 48 | 20 | 155638 | +205,630 / −570 |
| [C:/Users/NITRO/.codex/worktrees/pm-plan-review/buymed-project](D:/projects/pm-audit-20261215/2-status) | codex/pm-procurement-intelligence | 846aea6ea3ad | 34 | 13 | 169246 | +212,150 / −570 |

The first three workspaces had 198 changed entries across 183 unique paths. Fifteen paths overlapped with different content. Main had 60 paths matching its snapshot, Stage 1 had 59. Remaining paths can be inspected in [0-novel](D:/projects/pm-audit-20261215/0-novel), [1-novel](D:/projects/pm-audit-20261215/1-novel) and [2-novel](D:/projects/pm-audit-20261215/2-novel). These measurements describe a point in time. Other processes were building and testing concurrent changes, including another Compose stack. No external edits were adopted after the checkpoint without comparison.

**Recovery.** Local evidence is in [D:/projects/pm-audit-20261215](D:/projects/pm-audit-20261215). The verified [Git bundle](D:/projects/pm-audit-20261215/backup.bundle) covers every recorded ref, including 22 Codex refs. For each workspace numbered 0–2 in table order, `N-before.patch` and `N-after.patch` hold index and worktree binary diffs. `N-source.zip` contains modified and new files. `N-workspace.zip` and `N-sha.json` preserve and verify source plus selected ignored evidence (7,052 / 661 / 381 evidence entries). Additional assets are in `N-assets.zip` where present. No backup commit was created. Keep these local. Credentials, running databases and reproducible tool caches were outside the backup scope. To recover, use the original SHA in a fresh checkout of the bundle, then restore only the required source entries or apply the patches and add the corresponding untracked files. Avoid applying both representations to the same tracked files.

**Inventory detail.** [refs](D:/projects/pm-audit-20261215/refs), [graph](D:/projects/pm-audit-20261215/graph), [reflog](D:/projects/pm-audit-20261215/reflog), [trees](D:/projects/pm-audit-20261215/trees) and [objects](D:/projects/pm-audit-20261215/objects) record discovery. Per branch, replace slashes with underscores and use `.names` for paths, `.fork` for the merge-base comparison, `.commits` for cherry comparison and `.unique` for commits beyond the release. Per workspace `N-status`, `N-stat`, `N-num`, `N-head`, `N-cached`, `N-untracked`, `N-ignored`, `N-base` and `N-extra` retain the full breakdown. The command inventory covers all paths. Semantic review concentrated on trust boundaries and overlapping implementations. An auxiliary OCR review preview timed out on part of the tree and is not evidence of exhaustive line-by-line review.

### Integration choices

- The fourth worktree [C:/Users/NITRO/.codex/worktrees/pm-cleanup/buymed-project](C:/Users/NITRO/.codex/worktrees/pm-cleanup/buymed-project) uses `refactor/repository-wide-cleanup` at `b0b936ac89c7affd5ace9e55afb46a88a80d0a05`. Its single commit beyond the release adds bounded matching, projection, retrieval tests and the development comparison. This kept the tested release ancestry and a compatible retrieval schema. All cleanup changes remain local for inspection. The final patch is separate from the initial recovery data.
- From the Stage 1 workspace, integrated all nine additional paths covering observed identity, conflicting identifiers, and pagination key scoping. Retained the independent Go check and Python candidate selection. The release matcher could accept a verified supplier code despite a conflicting barcode. The snapshot already blocks that case. Expanded regression checks on the selected line.
- From `3611646`, adopted document status localization. For approvals, the shared source of truth is the Go queue query. Filtering the minimum step after paging would still produce incorrect pages. Preserve the chart UI, media, evaluation UI, acquisition work, real providers, indexes, prompts and OCR experiments in their original snapshot and archives. The dirty workspace also has different generated SQL, UI and demo assets. Do not pair generated output with mismatched query revisions.
- Preserve `e06d041` and `846aea6` on the procurement branch as research. The study protocol and synthetic corpus have independent value. The unfinished graph, streaming UI, optimizer and migration require their own design and regression review. Both lines introduce Goose version 0014. No migration was renumbered or merged.

### Reconciliation of the UI count

The release commit alone contributes +201,547 / −570. The main snapshot contributes +209,544 / −570. The live main workspace has **+204,000 / −570** across 825 paths relative to origin/main. Its 21 untracked text files add **5,604** lines, including a one-line local marker. Fifteen untracked media files add bytes only. The total is **+209,604 / −570**. This counts each endpoint path once, ignoring worktree caches. The component grouping below follows path and role heuristics.

| Component | Text paths | Added / deleted |
|---|---|---|
| contracts | 37 | +38,701 / −0 |
| generated | 33 | +33,043 / −0 |
| web | 127 | +30,405 / −0 |
| tests | 142 | +26,179 / −0 |
| Core | 94 | +24,606 / −0 |
| tooling | 58 | +12,009 / −119 |
| locks | 5 | +11,608 / −0 |
| AI | 42 | +9,886 / −0 |
| infra/config | 99 | +6,385 / −215 |
| docs | 80 | +4,417 / −236 |
| data | 57 | +3,870 / −0 |
| evaluation | 12 | +2,174 / −0 |
| DB | 13 | +2,137 / −0 |
| datasets | 26 | +1,696 / −0 |
| dataset tools | 8 | +1,291 / −0 |
| synthetic seed | 3 | +494 / −0 |
| formal | 6 | +422 / −0 |
| evidence | 4 | +281 / −0 |

### Thirty largest changes by lines added plus removed

| Rank | Path | Added | Deleted |
|---|---|---|---|
| 1 | `contracts/openapi/core.yaml` | 28832 | 0 |
| 2 | `apps/web/pnpm-lock.yaml` | 6565 | 0 |
| 3 | `contracts/generated/python/core.py` | 4682 | 0 |
| 4 | `contracts/openapi/internal.yaml` | 4673 | 0 |
| 5 | `contracts/generated/go/core/client.go` | 4437 | 0 |
| 6 | `contracts/openapi/ai.yaml` | 2697 | 0 |
| 7 | `services/core/internal/platform/db/queries/wp08.sql.go` | 2633 | 0 |
| 8 | `apps/web/lib/core.generated.ts` | 2584 | 0 |
| 9 | `contracts/generated/typescript/core.ts` | 2584 | 0 |
| 10 | `services/core/internal/platform/db/queries/procurement.sql.go` | 2411 | 0 |
| 11 | `scripts/ci/release_gate.py` | 2321 | 0 |
| 12 | `data/orchestration/requirements.txt` | 2282 | 0 |
| 13 | `services/core/internal/platform/db/queries/jobs.sql.go` | 1466 | 0 |
| 14 | `services/ai/uv.lock` | 1440 | 0 |
| 15 | `docs/spec-data-pipeline.md` | 1392 | 0 |
| 16 | `services/core/internal/procurement/orders.go` | 1360 | 0 |
| 17 | `services/core/internal/documents/documents.go` | 1253 | 0 |
| 18 | `data/uv.lock` | 1234 | 0 |
| 19 | `services/core/internal/platform/db/queries/review.sql.go` | 1233 | 0 |
| 20 | `services/core/internal/platform/db/queries/matching.sql.go` | 1218 | 0 |
| 21 | `tests/integration/test_wp08_receiving_inventory_invoicing.py` | 1176 | 0 |
| 22 | `services/core/internal/documents/extraction.go` | 1044 | 0 |
| 23 | `services/core/internal/invoicing/invoicing.go` | 1003 | 0 |
| 24 | `tests/integration/test_wp07_procurement.py` | 982 | 0 |
| 25 | `services/core/internal/review/review.go` | 980 | 0 |
| 26 | `evaluation/scripts/run_real_eval.py` | 966 | 0 |
| 27 | `services/core/internal/inventory/inventory.go` | 946 | 0 |
| 28 | `services/ai/pharmamatch/providers/model_gateway.py` | 945 | 0 |
| 29 | `scripts/ci/test_release_gates.py` | 901 | 0 |
| 30 | `services/core/internal/jobs/jobs.go` | 900 | 0 |

## B. Before and after

Comparison is against the isolated Stage 1 snapshot. Both measurements exclude ignored files and this report. Sizes are uncompressed working file bytes. Source LOC excludes blank lines and common full-line comment prefixes. Production includes runtime code, styles, migrations and data jobs. Synthetic seed programs, framework configuration and test fixtures are separate. Language subtotals cover the same source as component subtotals. Counts are approximations, particularly for mixed templates. Added regression fixtures and previously missing evidence checks increase some categories. No broad rewrite was attempted.

| Component | Files before → after | Physical lines before → after | Bytes before → after |
|---|---|---|---|
| AI | 39 → 39 | 8,255 → 8,363 | 276,646 → 280,457 |
| Core | 100 → 100 | 25,630 → 25,697 | 897,038 → 899,891 |
| DB | 16 → 16 | 2,185 → 2,185 | 125,493 → 125,493 |
| contracts | 37 → 37 | 38,979 → 38,980 | 1,418,182 → 1,418,608 |
| data | 55 → 55 | 3,246 → 3,246 | 125,308 → 125,308 |
| dataset tools | 8 → 8 | 1,291 → 1,291 | 43,814 → 43,814 |
| datasets | 25 → 25 | 1,471 → 1,471 | 384,569 → 384,569 |
| docs | 82 → 82 | 10,486 → 10,488 | 1,405,065 → 1,405,547 |
| evaluation | 11 → 11 | 1,317 → 1,317 | 47,931 → 47,931 |
| evidence | 4 → 4 | 281 → 281 | 27,226 → 27,226 |
| formal | 6 → 6 | 422 → 422 | 16,474 → 16,474 |
| generated | 35 → 35 | 33,489 → 33,411 | 1,006,757 → 1,005,414 |
| infra/config | 100 → 100 | 7,826 → 7,827 | 256,575 → 256,595 |
| locks | 5 → 5 | 11,608 → 11,548 | 726,996 → 723,141 |
| synthetic seed | 3 → 3 | 494 → 494 | 15,553 → 15,553 |
| tests | 142 → 143 | 25,526 → 25,918 | 945,643 → 959,786 |
| tooling | 57 → 57 | 13,193 → 13,193 | 503,463 → 503,463 |
| web | 125 → 125 | 28,769 → 28,780 | 1,038,140 → 1,038,315 |
| Total | 850 → 851 | 214,468 → 214,912 | 9,260,873 → 9,277,585 |

| Production LOC | Before | After |
|---|---|---|
| web | 28278 | 28288 |
| Core | 23726 | 23791 |
| AI | 7535 | 7645 |
| DB | 1959 | 1959 |
| data | 2962 | 2962 |
| Total | 64460 | 64645 |
| .tsx | 19996 | 20010 |
| .ts | 5275 | 5271 |
| .css | 3007 | 3007 |
| .mjs | 0 | 0 |
| .sql | 4807 | 4796 |
| .py | 10228 | 10338 |
| .go | 21147 | 21223 |

- Duplication on the fixed 343-file comparison scope (356 sources counted by the scanner), including seed and web config modules, with jscpd 4.0.5, eight lines and 65 tokens minimum, went from **99 clones, 1,656 lines, 2.05%** to **94 clones, 1,567 lines, 1.94%**. Similarity alone cannot establish redundancy. In particular the four workers share execution shape while their claim, failure and event behavior differ.
- History at discovery held 3,381 loose objects totaling 17.63 MiB with zero packs and zero garbage. Larger ignored trees contain installed dependencies, toolchains, build output, logs and benchmarks. They are outside tracked totals. History and the other worktrees were left intact.
- Largest final directories by bytes were services (2,008,670), contracts (1,910,641), apps (1,633,589), docs (1,168,847), data (525,943). Largest files were `contracts/openapi/core.yaml` (757,005), `contracts/identity-rules/gate-test-vectors.jsonl` (409,105), `apps/web/pnpm-lock.yaml` (224,125), `docs/spec (5).md` (195,816), `data/orchestration/requirements.txt` (185,355).
- Knip with TypeScript 5.9.3 reduced reported unused value exports from five to one generated client. The six file groups with exported type findings include shared and generated types. Keep these pending consumer review. Playwright discovers seven spec/support files by convention. Its Axe integration and CSS tooling are not safe deletion candidates based solely on import analysis. TanStack Table appears in the design requirements. Radix Tooltip had no runtime caller or dynamic registration and was removed. Knip now reports only TanStack Table among direct production packages.
- Vulture at 80% flagged two protocol arguments in `services/ai/pharmamatch/copilot/graph.py` both times. Their signatures are part of the tool interface. Deptry reported 15 raw dependency issues. Pillow/PIL, OpenTelemetry namespace packaging, Celery Redis transport and Uvicorn process entry explain several. Verify direct Starlette use and dependency pins against the frozen production environment before changing them.
- Go dependency traversal counted 515 packages including standard library. Go vet and golangci-lint check import errors and unused declarations. Web import traversal counts statically resolvable local edges including types, excluding packages and computed names. Both versions have 117 modules, 490 edges and five DFS back-edges. Each reported cycle passes through a type reference, including `PanelData` in `lib/model.ts` and `SheetRow` in `features/records/xlsx.ts`. No runtime cycle was confirmed. Python import cycles and cognitive complexity were not measured.

| Manifest | Direct before → after | Development or Go indirect before → after |
|---|---|---|
| apps/web/package.json | 21 → 20 | 15 → 15 |
| .agents/skills/verify-pharmamatch/package.json | 4 → 4 | 0 → 0 |
| data/pyproject.toml | 12 → 12 | 2 → 2 |
| services/ai/pyproject.toml | 13 → 13 | 10 → 10 |
| go | 15 → 15 | 24 → 24 |

### Complexity and evaluation

| AI function, Radon D or higher | Cyclomatic before | After |
|---|---|---|
| match_document_rows | 61 | 64 |
| _parse_tabular_rows | 58 | 58 |
| evaluate_gates_from_dict | 54 | 55 |
| component_evidence | 45 | 47 |
| _route | 41 | 41 |
| execute_extract_job | 42 | 40 |
| _scan_zip_or_xlsx | 37 | 37 |
| verify_workload_token | 32 | 32 |
| build_observed_for_candidate | 27 | 31 |
| _parse_text_lines_to_rows | 30 | 30 |

The high-risk control flow lies in document orchestration, parsing, identity gates and Copilot routing. In Go, the match recording transaction, document application and PO approval combine multiple invariants. In the UI, review decisions and invoice reconciliation combine paging, validation and stale-version handling. Extracting a generic mutation or retry layer here risks dropping a precondition. Keep the existing scoped request helpers and isolate individual business rules with regression tests first.

The same pinned development split ran against archived snapshot code and the final workspace, using the frozen data environment, text-only CSV, stub model and disabled calibration. Dataset SHA-256 `06be8ca73ebc0c28fccdfa4d34ff516d3910f8182801666a3902d536b6307f2e`. The manifest records HEAD on both runs. Separate source fingerprints identify the uncommitted runtime. There were 2,400 rows, of which 1,560 had a unique answer. The table shows retrieval quality on those 1,560 rows and the number sent to review across all rows.

| Method | Top 1 | Recall@10 | Review rows |
|---|---|---|---|
| bm25_only | 18.72% → 18.72% | 98.59% → 98.59% | 2400 → 2400 |
| calibrated_policy | 0.00% → 0.00% | 0.00% → 0.00% | 2400 → 2400 |
| dense_only | 7.82% → 7.82% | 51.03% → 51.03% | 2400 → 2400 |
| exact_only | 0.00% → 0.00% | 0.00% → 0.00% | 2400 → 2400 |
| fuzzy_only | 13.65% → 13.65% | 92.24% → 92.24% | 2400 → 2400 |
| hybrid_rerank | 36.60% → 36.60% | 99.04% → 99.04% | 2400 → 2400 |
| hybrid_rerank_gates | 0.00% → 0.00% | 0.00% → 0.00% | 2400 → 2400 |
| hybrid_rrf | 36.60% → 36.60% | 98.72% → 98.72% | 2400 → 2400 |

**Baseline failure persists.** FAIL → FAIL. Verified identifier decisions were 0 → 0. Expected exact decisions missed were 760 → 760. Precision and the error rate among auto decisions are undefined. No calibrated decisions were made. Zero provider requests and zero tokens were consumed. The local all-methods computation took p50/p95 124.69/229.40 ms before and 129.64/244.94 ms after. Shared CPU and disk contention preclude a latency improvement claim. External inference, OCR quality, grounding precision, hosted cost and live provider behavior were not measured. This development comparison is ineligible for release.

A diagnostic replay of the final input adapter found 1,360 rows with mapped active codes. G03 and G04 conflicted on all 1,360 and G05 on 281. For example, a synthetic description gives a strength ending in `500mg/1` without the ingredient identifier or denominator unit. The CSV adapter cannot reconstruct all required evidence. Compare `evaluation/scripts/comparison_inputs.py` and `evaluation/scripts/comparison.py` to the generator before changing labels or policy. Never copy missing evidence from the expected candidate or relax the gates to improve the score.

## C. Cleanup and decision ledger

Risk refers to the consequence of a wrong change. Every changed tracked path can be recovered independently from the baseline SHA, including deleted symbols. Regenerate bindings from restored sources. No tests or user assets were removed.

| Action and risk | Component and evidence | Disposition and verification |
|---|---|---|
| DELETE · low | `apps/web/package.json` • `@radix-ui/react-tooltip`. Knip and reference searches on release descendants showed a manifest-only dependency, with no component, registry or CLI consumer. | pnpm removed its direct entry and unused `@radix-ui/react-visually-hidden@1.2.16` lock record. No package upgraded. Offline frozen install passed. Recover the manifest and lock together at the baseline SHA. |
| SIMPLIFY · medium | `services/core/internal/tenant/service.go` • the list serializer emits stepId, while the paginator signed the missing id. | The paginator now signs the SQL sort key for approval lists. The race test rejects replay under another tenant. A live one-item page probe returned HTTP 422 on page two before the repair and two ordered HTTP 200 pages afterward. The AT-18 assertion follows cursors. |
| DELETE · low | `apps/web/features/records/format.ts` • `currentDate` had no call sites, registry or framework entry. | Removed unused local-time helper. Knip, type checking and web tests. |
| SIMPLIFY · low | `apps/web/components/nav.tsx` • `Account`, `apps/web/features/purchasing/calculations.ts` • `normalNumber`. Only same-module consumers. | Kept both declarations private. Type checks, navigation and order tests. |
| MERGE · low | `apps/web/server/transport.ts` • `readJson` had one caller, `readAction`. | Inlined its body. Kept request origin, limits and JSON failures. Web and browser tests. |
| MERGE · low | `services/ai/pharmamatch/workers/{scan,extract,match,index}_worker.py` duplicated private `_default_worker_id`, `_default_traceparent` and inline lease defaults. | Shared `default_worker_id`, `default_traceparent` and `lease_settings` in `workers/base.py`. Kept Celery task names, claim and failure paths. Sixteen checks on both versions and AI tests. |
| SIMPLIFY · medium | `apps/web/components/documents/index.tsx` • repeated stage logic missed processing and queued-for-match states. | One localized stage calculation. The SSR regression failed first and then passed. |
| SIMPLIFY · high | `apps/web/components/procurement/approvals.tsx` • All and Pending requested the same data. `services/core/queries/procurement.sql` • `ListPendingApprovalQueue` paged future steps. | Removed duplicate tab, reset paging on filter change, selected the next pending step before LIMIT, checked prior approvers on the same tenant and revision in `internal/procurement/orders.go`. Write-time authorization remains authoritative. SQL replay with reversed UUID order and two actors passed. Added AT-18 assertions. |
| DELETE · high | `services/core/internal/matching/matching.go` • `validDecision` and result aggregation accepted and counted human-only MANUAL_MATCHED and EXCLUDED. | Removed those worker paths and corresponding internal schema options. Human review retains both actions. Contract and Go policy tests. |
| MERGE · high | `services/core/queries/matching.sql` • `ListExtractedRowsWithRevisionIDByRun` and `GetCurrentExtractedRowRevision` served only queue construction and result validation. | Extended `queries/extraction.sql` • `ListExtractedRowsByRun` for the current run. One read at enqueue replaces two, one read at result validation replaces one per row. Propagate errors and prompt flags, validate lease run, document, exact row set, revision and source keys before writes. Go batch tests cover duplicate, stale, missing, reordered and foreign input. |
| SIMPLIFY · high | `services/core/internal/review/apply.go` • per-row SKU reads, repeated provenance insertion and silently skipped rows. | `queries/review.sql` joins current row and SKU revisions. Reject missing decisions and stale or inactive SKU selections for quote/list writes. Explicit exclusion wins. Historical invoices keep PO semantics. Reuse the provenance insert. Go review tests. |
| KEEP · high | `services/ai/pharmamatch/matching/{engine,observations,gates}.py`, `parsers/money_and_fields.py`, `clients/core_internal.py`, `services/core/internal/matching/{observations,sql_gates,gates}.go`. | Integrated ID conflict handling and page-scoped request keys. Compare all recognized route evidence and block conflicting raw or structured routes on both sides, even for exact IDs. Python regressions failed before repair, then 54 targeted cases passed. Go gate tests passed. The development comparison remains red. |
| GENERATE · medium | OpenAPI and sqlc consumers include API handlers, workers and frontend. | Updated contracts first. Regenerated extraction, matching, procurement and review sqlc bindings using `make generate`. No hand-edited generated files. |
| KEEP · medium | Catalog, fulfillment, reporting, review and procurement components share `useList`, `useSave` and transport. | Preserve tenant-scoped queries, distinct invoice and receipt state, VND arithmetic, evidence review, audit and approval checks. Browser tests cover the local demo only. |
| KEEP · high | Python ranking, indexing, provider boundary, Copilot graph, Go SQL gates and persistence. | Retrieval and reranking suggest candidates. Go checks tenant, revision, authority and business conflicts. Preserve independent validation, transaction ownership, audit, outbox and human confirmation. |
| ARCHIVE · high | Procurement experiments, real provider adapters and demo media. | Kept original branches, snapshots and verified local archives. No live model, external dispatch or payment was enabled. |
| KEEP · medium | `.agents/skills/verify-pharmamatch/` journeys and integration tests. | Browser-to-database evidence differs from API/RLS checks and demo UX tests. Keep separate execution paths. |
| SIMPLIFY · low | `AGENTS.md` and `apps/web/tsconfig.json`. | Reuse and consumer search, justification of new layers, removal of superseded paths, focused diff review and evidence hygiene. Existing type checks enforce unused locals and parameters. Kept advisory dependency and clone scans outside CI until false positives can be scoped. |

## D. Verification record

### Results by scope

| Check | Observed result | Seconds |
|---|---|---:|
| make lint | PASSED · 15 checks and 30 negative cases | 334.6 |
| make test | PASSED · Go race suite, 149 AI tests, 105 web tests, 2 scope tests, 5 CI tests and original input checksums | 406.5 |
| make test-contract | PASSED · API envelopes and generated clients | 42.2 |
| make test-security | PASSED · 9 passed with 12 subtests plus workload and DB checks | 415.5 |
| AT-18 | PASSED · self-approval, distinct approvers, queue eligibility and revision checks | 13.8 |
| Live approval pages | PASSED · two distinct step IDs in SQL order at limit 1 | 2.3 |
| make health | PASSED · 13 services ready | 9.9 |
| make smoke | PASSED · Core, web, AI, OIDC and cross-tenant denial | 3 |
| make test-integration | PASSED · full stack, WP01–02, WP04–11 | 467.6 |
| make test-e2e | FAILED · enabled browser and API scopes | 178.6 |
| Evaluation unit suite | PASSED · 132 passed | 143.3 |
| Data unit suite | PASSED · 94 passed, 9 skipped | 129.3 |
| Production web build | PASSED · Next webpack | 85.9 |
| Demo Playwright | PASSED · 33 passed in Chromium | 418.5 |
| Web tests after dependency removal | PASSED · Vitest | 78.9 |
| Web lint after dependency removal | PASSED · ESLint, stylelint and token guard | 64.6 |
| Web type check after dependency removal | PASSED · tsc | 11.2 |
| Final clean web build | PASSED · tracked app sources, linked frozen node_modules, separate output | 480.1 |
| Final demo Playwright | FAILED · Chromium, 1 worker | 353.8 |
| Development comparison before | BASELINE FAILURE · 760 required exact decisions missed | 368.7 |
| Development comparison after | FAILED · 760 required exact decisions missed | 382.4 |
| make test-e2e after Docker recovery | PASSED · enabled live browser and API scopes | 1058.7 |
| Demo Playwright repeat | PASSED · 33 tests, unchanged final build | 280.6 |
| make smoke after recovery | PASSED · final production web build and API | 7.8 |
| make down | PASSED · audit project only | 10.2 |

The original security run and AT-18 used the isolated runtime before the final pagination repair. The separate live probe below exercised both pages on the rebuilt Go API. The removal of an unused web dependency was followed by separate web checks. The final Compose retry mounts the new production web build and the rebuilt API. The initial live E2E attempt lost Docker connectivity during document checks. After Docker Desktop restarted, an isolated Compose restart restored all 13 services. The 32 WP04–WP11 integration tests passed, with foundation and catalog tested separately in the same target. A demo run reported 170 px of overflow at 375 px on the Vietnamese purchase-request page. Three consecutive repetitions and a full unchanged 33-test rerun passed. The cause remains unconfirmed. The synthetic demo uses its own persistence and cannot establish live tenant or database behavior.

### Reproduced failures and repairs

```text
5 failed, 46 passed in 17.05s
51 passed in 2.14s
2 failed, 1 passed, 45 deselected in 3.30s
54 passed in 4.85s
    service_test.go:25: cursor returned "", INVALID_CURSOR
ok  	pharmamatch/core/internal/tenant	5.004s
Two distinct ordered approval steps confirmed using limit=1
```

The approval unit test also rejected cursor reuse under a different tenant. Independent review found the incomplete batch, duplicate-approver, ambiguous-route and step cursor defects. After repair the reviewer found no new pagination defect. This does not confer release approval.

The first attempts at `make test` after the cursor fix, `make lint` after that fix, `make test-integration` and `make test-e2e` lost their process handles before recording a final exit. These attempts count as BLOCKED. Only subsequent completed commands count as evidence. The early enabled journey passed sign-in and catalog before interruption. No held-open session is counted as a pass. The local test evidence is under `artifacts/wp01` and `artifacts/verify`.

| Browser scope | Most recent recorded status | Steps |
|---|---|---:|
| [auth-and-tenant-isolation](C:/Users/NITRO/.codex/worktrees/pm-cleanup/buymed-project/artifacts/verify/auth-and-tenant-isolation/test-results.json) | passed | 8 |
| [catalog-and-indexing](C:/Users/NITRO/.codex/worktrees/pm-cleanup/buymed-project/artifacts/verify/catalog-and-indexing/test-results.json) | passed | 10 |
| [document-ingestion-ocr](C:/Users/NITRO/.codex/worktrees/pm-cleanup/buymed-project/artifacts/verify/document-ingestion-ocr/test-results.json) | passed | 7 |
| [entity-resolution-review](C:/Users/NITRO/.codex/worktrees/pm-cleanup/buymed-project/artifacts/verify/entity-resolution-review/test-results.json) | passed | 5 |
| [procurement-copilot-and-ai-ops](C:/Users/NITRO/.codex/worktrees/pm-cleanup/buymed-project/artifacts/verify/procurement-copilot-and-ai-ops/test-results.json) | passed | 9 |
| [procurement-sourcing-approvals](C:/Users/NITRO/.codex/worktrees/pm-cleanup/buymed-project/artifacts/verify/procurement-sourcing-approvals/test-results.json) | passed | 5 |
| [receiving-lots-inventory](C:/Users/NITRO/.codex/worktrees/pm-cleanup/buymed-project/artifacts/verify/receiving-lots-inventory/test-results.json) | passed | 6 |
| [three-way-invoice-reconcile](C:/Users/NITRO/.codex/worktrees/pm-cleanup/buymed-project/artifacts/verify/three-way-invoice-reconcile/test-results.json) | passed | 6 |
**Release boundary.** All eight enabled scopes passed on the last run, covering 56 recorded steps. Each scope reports the same single deferred assertion, AT-38, the frozen M09 evaluation gate. The release checklist remains pending. No sealed data was opened. The earlier service interruption produced disconnects in the first two document security checks and failed health probes in later scopes. The entire enabled suite passed after Docker recovered. All audit containers and the network were removed with make down. The temporary project and port redirects were reversed and checked against HEAD.

**Recovery check.** The original three HEADs and all 198 changed entries matched the source checkpoint on reinspection. [Full patch](D:/projects/pm-audit-20261215/final.patch) includes this report and the new Go cursor regression. [Per-file diff](D:/projects/pm-audit-20261215/final-num) records the complete final delta. An alternate index is used to verify that applying the patch to the original snapshot reproduces the reviewed tree. The real index remains untouched.

Commands are local. The run ledger below includes unsuccessful setup attempts and red tests. Durations are elapsed seconds under concurrent load. They include startup and compilation and are unsuitable as a performance benchmark. The first web suite passed 105 tests, the first AI suite passed 140, and 16 worker checks passed before and after consolidation. The initial Go coverage compile ran out of disk space. A later attempt encountered a missing cache entry after cleanup of recently generated cache files. Checks then used private caches. The database-backed Go run passed with 14.5% statement coverage before the final route and cursor adjustments. The affected packages passed again after those adjustments. The final cursor test also ran with the race detector. No comparable baseline coverage or repository-wide coverage was measured.

**Environment.** Bootstrap passed before editing. The initial full Compose rebuild ran out of storage. Docker Desktop later reported a WSL volume error. A private PostgreSQL 16 instance was also used for migrations and tests, bound to loopback on 16437 after Windows denied 56437. Its setup command resumed after shutdown and an extra migration attempt failed against the stopped server. The successful migration and seed are recorded separately. Once Docker recovered, the audit used project `pmaudit1215`, database port 55437 and an external Compose override. Existing local runtime images loaded the freshly built Linux Go executables, current Python modules, model manifest and production Next build via read-only mounts. Temporary port and project redirects were confined to the isolated worktree and removed after shutdown. Full immutable-image reproducibility remains unverified.

**How to read failed attempts.** The red contract, UI, worker and SQL checks exposed specific defects before their fixes. Stage 1 and route cases were red before their respective changes. The first Knip run was incompatible with the TypeScript version. Pinning 5.9.3 produced actionable output. Raw Knip, Deptry and Vulture exit codes reflect findings. The AI environment lacked a data dependency for evaluation, so that suite was repeated in the frozen data environment. Two incomplete archived comparison setups lacked `scripts/ci` then `data/uv.lock`. The corrected archive and final runs use the same inputs. Early approval probes hit local module shadowing and indentation errors before the successful replay. The initial graph scan read CRLF paths incorrectly and was replaced by the validated traversal. pnpm rejected the initial remove flag and the offline registry metadata was incomplete. A lockfile-only resolution in a separate directory succeeded and removed only the two unused package records. The app then installed offline with the generated lock frozen. The first smoke check expected catalog SKUs in both tenants. The bootstrap seed creates identities and tenant fixtures. Catalog integration must populate the catalog.

See [local command log](D:/projects/pm-audit-20261215/runs.log) for full paths. Each run label maps to a local log under the same directory, where available. Commands run from the appropriate service folder when relative. Discovery, backup and diffs are listed in section A.

| Run | Command | Result | Exit | Seconds |
|---|---|---|---|---|
| red-contract | `services/ai/.venv/Scripts/python.exe scripts/wp01/test_contract.py -k test_match_worker` | BASELINE FAILURE | 1 | 16 |
| jscpd-before | `$A/analysis/node_modules/.bin/jscpd.cmd --min-lines 8 --min-tokens 65 --reporters json --silent --output $A/dup-before $A/clone-before` | PASSED | 0 | 99 |
| generate-contract | `make generate` | PASSED | 0 | 28.8 |
| db-up | `docker compose -p pmaudit1215 --env-file .env.wp01 -f compose.yaml -f $A/ports.yaml up -d --wait postgres` | PASSED | 0 | 210.1 |
| web-before | `./node_modules/.bin/vitest.cmd run --maxWorkers=1` | PASSED | 0 | 234.9 |
| worker-before | `./.venv/Scripts/python.exe $A/worker_check.py` | PASSED | 0 | 9.2 |
| ai-before | `./.venv/Scripts/python.exe -m pytest -q` | PASSED | 0 | 321 |
| vulture-before | `$A/tools/Scripts/vulture.exe pharmamatch app tests --min-confidence 80` | FAILED | 3 | 8 |
| deptry-before | `$A/tools/Scripts/deptry.exe .` | FAILED | 1 | 11.3 |
| radon | `$A/tools/Scripts/radon.exe cc pharmamatch -s -n D` | PASSED | 0 | 5.8 |
| worker-after | `./.venv/Scripts/python.exe $A/worker_check.py` | PASSED | 0 | 14.3 |
| ruff | `./.venv/Scripts/ruff.exe check .` | PASSED | 0 | 0.4 |
| ruff-format | `./.venv/Scripts/ruff.exe format --check .` | PASSED | 0 | 0.2 |
| tsc-before | `./node_modules/.bin/tsc.cmd --noEmit --noUnusedLocals --noUnusedParameters` | PASSED | 0 | 84.4 |
| knip-before | `$A/analysis/node_modules/.bin/knip.cmd --reporter compact --no-progress` | BLOCKED | 1 | 11.9 |
| db-migrate | `go -C services/core run ./cmd/migrate` | PASSED | 0 | 162.7 |
| db-seed | `go -C services/core run ./cmd/seed` | BLOCKED | 1 | 24.8 |
| red-queue | `py -3.12 $A/queue.py` | BASELINE FAILURE | 1 | 3.4 |
| red-doc | `./node_modules/.bin/vitest.cmd run tests/documents-jobs.test.ts --maxWorkers=1` | BASELINE FAILURE | 1 | 35.6 |
| green-queue | `py -3.12 $A/queue.py` | PASSED | 0 | 3.2 |
| red-worker | `go -C services/core test -run TestWorkerDecisions ./internal/matching` | BASELINE FAILURE | 1 | 363.5 |
| knip-pinned | `$A/analysis/node_modules/.bin/knip.cmd --reporter compact --no-progress` | FAILED | 1 | 23.6 |
| db-seed-local | `go -C services/core run ./cmd/seed` | PASSED | 0 | 7.5 |
| ai-after | `./.venv/Scripts/python.exe -m pytest -q` | PASSED | 0 | 146.8 |
| vulture-after | `$A/tools/Scripts/vulture.exe pharmamatch app tests --min-confidence 80` | FAILED | 3 | 1.6 |
| green-web | `./node_modules/.bin/vitest.cmd run tests/documents-jobs.test.ts tests/procurement-ui.test.ts --maxWorkers=1` | PASSED | 0 | 19.3 |
| go-before | `go -C services/core test -count=1 -cover ./...` | BLOCKED | 1 | 604.5 |
| vet-before | `go -C services/core vet ./...` | PASSED | 0 | 45.5 |
| generate-queue | `make generate` | PASSED | 0 | 9.7 |
| web-lint | `corepack.cmd pnpm@9.15.9 lint` | PASSED | 0 | 91.5 |
| worker-gates | `go -C services/core test -count=1 ./internal/matching` | PASSED | 0 | 11.9 |
| generate-review | `make generate` | PASSED | 0 | 7.6 |
| test-contract | `make test-contract` | PASSED | 0 | 55.7 |
| eval | `services/ai/.venv/Scripts/python.exe -m pytest -q tests/eval` | BLOCKED | 2 | 7.8 |
| web-type | `corepack.cmd pnpm@9.15.9 typecheck` | PASSED | 0 | 18.1 |
| review | `go -C services/core test -count=1 ./internal/review ./internal/procurement ./internal/matching` | PASSED | 0 | 15.1 |
| web-after | `./node_modules/.bin/vitest.cmd run --maxWorkers=1` | PASSED | 0 | 43.7 |
| knip-after | `$A/analysis/node_modules/.bin/knip.cmd --reporter compact --no-progress` | FAILED | 1 | 9.8 |
| db-restart | `docker compose -p pmaudit1215 --env-file .env.wp01 -f compose.yaml -f $A/ports.yaml up -d --wait postgres` | PASSED | 0 | 6.9 |
| data-sync | `uv sync --project data --frozen` | PASSED | 0 | 146.5 |
| stage-red | `./.venv/Scripts/python.exe -m pytest -q tests/test_hybrid_retrieval.py tests/test_observed_identity.py` | BASELINE FAILURE | 1 | 63.3 |
| up | `make up` | BLOCKED | 2 | 190.6 |
| db-go | `go -C services/core test -count=1 ./...` | PASSED | 0 | 232.5 |
| stage-go-red | `go -C services/core test -count=1 ./internal/matching` | BLOCKED | 1 | 65.4 |
| eval-data | `data/.venv/Scripts/python.exe -m pytest -q tests/eval` | PASSED | 0 | 143.3 |
| coverage | `go -C services/core test -count=1 -coverprofile $A/go.cover ./...` | BLOCKED | 1 | 71.7 |
| stage-green | `./.venv/Scripts/python.exe -m pytest -q tests/test_hybrid_retrieval.py tests/test_observed_identity.py` | PASSED | 0 | 5.2 |
| stage-ruff | `./.venv/Scripts/ruff.exe check .` | PASSED | 0 | 1.2 |
| stage-format | `./.venv/Scripts/ruff.exe format --check .` | PASSED | 0 | 0 |
| stage-types | `uv run --frozen pyright` | PASSED | 0 | 13.9 |
| docker-start | `docker desktop start --timeout 120` | PASSED | 0 | 5.3 |
| data-tests | `data/.venv/Scripts/python.exe -m pytest -q data/tests -m not integration` | PASSED | 0 | 129.3 |
| stage-core | `go -C services/core test -count=1 ./internal/matching` | PASSED | 0 | 83.3 |
| initdb | `$R/.local/dp-native/package/native/bin/initdb.exe -D $W/.local/audit-pg -U postgres -A scram-sha-256 --pwfile $W/.local/temporary-setup.pw --locale=C -E UTF8` | PASSED | 0 | 12.3 |
| pgstart | `$R/.local/dp-native/package/native/bin/pg_ctl.exe -D $W/.local/audit-pg -l $W/.local/pg.log -o -p 56437 -h 127.0.0.1 -w start` | BLOCKED | 1 | 0.4 |
| web-build | `corepack.cmd pnpm@9.15.9 build` | PASSED | 0 | 85.9 |
| generate-final | `make generate` | PASSED | 0 | 6.5 |
| native-db-migrate | `go -C services/core run ./cmd/migrate` | PASSED | 0 | 40.1 |
| native-db-seed | `go -C services/core run ./cmd/seed` | BLOCKED | 1 | 8.6 |
| native-seeded | `go -C services/core run ./cmd/seed` | PASSED | 0 | 3 |
| compare-base | `$W/data/.venv/Scripts/python.exe -m evaluation.scripts.comparison --corpus $R/artifacts/data/development-v4 --output $A/comparison-base` | BLOCKED | 1 | 1.4 |
| ui-demo | `corepack.cmd pnpm@9.15.9 exec playwright test -c tests/playwright.config.ts --workers=1` | PASSED | 0 | 418.5 |
| linux | `go -C services/core build -trimpath -o $W/.local/linux/ ./cmd/api ./cmd/dispatcher` | PASSED | 0 | 252.9 |
| core-final | `go -C services/core test -count=1 -coverprofile=$A/core.cover ./...` | PASSED | 0 | 324 |
| route-red | `./.venv/Scripts/python.exe -m pytest -q tests/test_observed_identity.py -k conflicting_routes` | FAILED | 1 | 12.5 |
| go-route | `go -C services/core test -count=1 ./internal/matching ./internal/review ./internal/procurement` | PASSED | 0 | 31 |
| route-green | `./.venv/Scripts/python.exe -m pytest -q tests/test_observed_identity.py tests/test_hybrid_retrieval.py` | PASSED | 0 | 12.8 |
| ruff-final | `./.venv/Scripts/ruff.exe check .` | PASSED | 0 | 1.3 |
| format-final | `./.venv/Scripts/ruff.exe format --check .` | PASSED | 0 | 0.2 |
| linux-final | `go -C services/core build -trimpath -o $W/.local/linux/ ./cmd/api ./cmd/dispatcher` | PASSED | 0 | 43.8 |
| types-final | `uv run --frozen pyright` | PASSED | 0 | 26 |
| approval-final | `py -3.12 $A/approval.py` | BLOCKED | 1 | 1.2 |
| lint | `make lint` | PASSED | 0 | 501.5 |
| approval-query | `py -3.12 -P $A/approval.py` | BLOCKED | 1 | 2.3 |
| approval-check | `py -3.12 -P $A/approval.py` | PASSED | 0 | 1.7 |
| pgstart | `$R/.local/dp-native/package/native/bin/pg_ctl.exe -D $W/.local/audit-pg -l $W/.local/pg.log -o -p 16437 -h 127.0.0.1 -w start` | PASSED | 0 | 680.6 |
| pg-stop | `$R/.local/dp-native/package/native/bin/pg_ctl.exe -D $W/.local/audit-pg -w stop -m fast` | PASSED | 0 | 0.5 |
| compare-clean | `$W/data/.venv/Scripts/python.exe -m evaluation.scripts.comparison --corpus $R/artifacts/data/development-v4 --output $A/comparison-clean` | FAILED | 1 | 315.7 |
| contracts-final | `make test-contract` | PASSED | 0 | 64.6 |
| compare-baseline | `$W/data/.venv/Scripts/python.exe -m evaluation.scripts.comparison --corpus $R/artifacts/data/development-v4 --output $A/comparison-before` | BLOCKED | 1 | 294 |
| probe | `data/.venv/Scripts/python.exe -P $A/probe.py $R/artifacts/data/development-v4` | PASSED | 0 | 5.2 |
| native-migrate | `go -C services/core run ./cmd/migrate` | BLOCKED | 1 | 2.3 |
| jscpd-after | `$A/analysis/node_modules/.bin/jscpd.cmd --min-lines 8 --min-tokens 65 --reporters json --silent --output $A/dup-after $A/clone-after` | PASSED | 0 | 68.2 |
| graph-check | `node $A/graph.cjs` | BLOCKED | 0 | 0.9 |
| radon-final | `$A/tools/Scripts/radon.exe cc pharmamatch -s -n D` | PASSED | 0 | 2.6 |
| imports-final | `node $A/graph.cjs` | PASSED | 0 | 1.6 |
| runtime | `docker compose -p pmaudit1215 --env-file .env.wp01 up -d --no-build --pull never --wait --wait-timeout 300` | PASSED | 0 | 193.6 |
| migrate | `make migrate` | PASSED | 0 | 14.5 |
| seed | `make seed` | PASSED | 0 | 4.7 |
| health | `make health` | PASSED | 0 | 13.3 |
| smoke | `make smoke` | FAILED | 2 | 4 |
| compare-before | `$W/data/.venv/Scripts/python.exe -m evaluation.scripts.comparison --corpus $R/artifacts/data/development-v4 --output $A/comparison-start` | BASELINE FAILURE | 1 | 368.7 |
| compare-final | `$W/data/.venv/Scripts/python.exe -m evaluation.scripts.comparison --corpus $R/artifacts/data/development-v4 --output $A/comparison-final` | FAILED | 1 | 382.4 |
| generate-check | `make generate` | PASSED | 0 | 14.4 |
| test | `make test` | PASSED | 0 | 743.1 |
| cursor-red | `go -C services/core test -race -count=1 ./internal/tenant` | BASELINE FAILURE | 1 | 60.2 |
| generate-cursor | `make generate` | PASSED | 0 | 6.1 |
| security | `make test-security` | PASSED | 0 | 415.5 |
| cursor-green | `go -C services/core test -race -count=1 ./internal/tenant` | PASSED | 0 | 21.5 |
| approval-live | `uv run --frozen --project services/ai pytest -q tests/integration/test_wp07_procurement.py -k at18` | PASSED | 0 | 13.8 |
| smoke-catalog | `make smoke` | FAILED | 2 | 7.4 |
| cursor-api-red | `services/ai/.venv/Scripts/python.exe -P $A/live_cursor.py` | BASELINE FAILURE | 1 | 2.6 |
| cursor-linux | `go -C services/core build -trimpath -o $W/.local/linux/api-final ./cmd/api` | PASSED | 0 | 268.5 |
| api-reload | `docker compose -p pmaudit1215 --env-file .env.wp01 up --no-build --pull never --no-deps -d --wait --wait-timeout 120 core` | PASSED | 0 | 8.1 |
| cursor-api-green | `services/ai/.venv/Scripts/python.exe -P $A/live_cursor.py` | PASSED | 0 | 2.3 |
| health-final | `make health` | PASSED | 0 | 9.9 |
| remove-preview | `corepack.cmd pnpm@9.15.9 remove --offline --lockfile-only @radix-ui/react-tooltip` | BLOCKED | 1 | 1.6 |
| remove-preview2 | `corepack.cmd pnpm@9.15.9 remove --lockfile-only @radix-ui/react-tooltip` | BLOCKED | 1 | 2.1 |
| lock-preview | `corepack.cmd pnpm@9.15.9 install --offline --lockfile-only` | BLOCKED | 1 | 1.5 |
| lint-verified | `make lint` | PASSED | 0 | 334.6 |
| lock-verify | `corepack.cmd pnpm@9.15.9 install --ignore-scripts --lockfile-only --fetch-retries=1` | PASSED | 0 | 38.4 |
| contracts-verified | `make test-contract` | PASSED | 0 | 42.2 |
| unit-verified | `make test` | PASSED | 0 | 406.5 |
| web-frozen | `corepack.cmd pnpm@9.15.9 install --offline --frozen-lockfile` | PASSED | 0 | 6 |
| knip-final | `$A/analysis/node_modules/.bin/knip.cmd --reporter compact --no-progress` | FAILED | 1 | 12.3 |
| web-deps-test | `corepack.cmd pnpm@9.15.9 test` | PASSED | 0 | 78.9 |
| smoke-two-tenants | `make smoke` | PASSED | 0 | 3 |
| web-deps-lint | `corepack.cmd pnpm@9.15.9 lint` | PASSED | 0 | 64.6 |
| web-deps-typecheck | `corepack.cmd pnpm@9.15.9 typecheck` | PASSED | 0 | 11.2 |
| jscpd-after | `$A/analysis/node_modules/.bin/jscpd.cmd --min-lines 8 --min-tokens 65 --reporters json --silent --output $A/dup-after $A/clone-after` | PASSED | 0 | 58.7 |
| integration-verified | `make test-integration` | PASSED | 0 | 467.6 |
| links-verified | `node $A/graph.cjs` | PASSED | 0 | 1.6 |
| smoke-verified | `make smoke` | PASSED | 0 | 4.1 |
| e2e-verified | `make test-e2e` | FAILED | 2 | 178.6 |
| web-build-final | `corepack.cmd pnpm@9.15.9 build` | PASSED | 0 | 480.1 |
| docker-resume | `docker desktop start --timeout 120` | PASSED | 0 | 34.6 |
| resume-stack | `docker compose -p pmaudit1215 --env-file .env.wp01 up --no-build --pull never -d --wait --wait-timeout 240` | PASSED | 0 | 72.3 |
| ready-latest | `make health` | PASSED | 0 | 10 |
| smoke-latest | `make smoke` | PASSED | 0 | 7.8 |
| demo-final | `corepack.cmd pnpm@9.15.9 exec playwright test -c tests/playwright.config.ts --workers=1` | FAILED | 1 | 353.8 |
| demo-recheck | `corepack.cmd pnpm@9.15.9 exec playwright test -c tests/playwright.config.ts --workers=1 --repeat-each=3 -g responsive workspace vi` | PASSED | 0 | 56.2 |
| demo-confirm | `corepack.cmd pnpm@9.15.9 exec playwright test -c tests/playwright.config.ts --workers=1` | PASSED | 0 | 280.6 |
| journeys | `make test-e2e` | PASSED | 0 | 1058.7 |
| down | `make down` | PASSED | 0 | 10.2 |

Additional checks and limits

- PASSED · `git bundle verify`, ref coverage, SHA-256 ZIP readback, branch and worktree inventory, production metrics, native SQL probe, generated client comparisons and `git diff --check`. The final graph scan used `node $A/graph.cjs` with local TypeScript module preprocessing. Historical objects were examined using `git count-objects -vH`. Only audit-generated cache files were targeted.
- FAILED · Redacted Gitleaks scan across 46 commits found one historical generic-key pattern in `services/core/internal/auth/verify_test.go:11` at `74b739a`. The current fixture uses random material. Treat as historical test data pending confirmation. No credential value was copied here.
- BLOCKED · Full fresh image rebuild and exhaustive delegated review preview. Static inventories cover paths and automated checks cover selected behaviors. Codegraph had no initialized index.
- NOT RUN · Sealed evaluations, real providers, paid inference, supplier dispatch, payments, deployment, publishing, production smoke, destructive recovery drills and release certification. No additional release scenarios are marked complete.

## E. Outstanding work

1. **Repair the comparison input contract.** Reproduce the 760 missing exact decisions against a separately versioned, fully specified synthetic fixture and validate abstention on partial descriptions. A correct retrieval rank alone cannot authorize automatic selection. Keep calibration off.
2. **Correct the real-data scorer before use.** In the main snapshot, `evaluation/scripts/run_real_eval.py:676–705` can count a wrong automatic choice as zero false autos when the conflict flag is absent. An independent synthetic A/B example reproduced it. Test wrong labels, no-match labels and conflict cases independently. The real evaluator has a different data contract from the development harness. Keep it isolated.
3. **Repair procurement research validity.** In `datasets/procurement/generator.py:758–798`, predictable IDs exposed outcomes on 100/100 synthetic training examples in independent review. Shuffle opaque IDs independently of outcomes. In `datasets/procurement/oracle.py:213–240,530,691`, both solvers use common filtering and reported an optimal feasible cost of 500,000,000 despite missing shipping on a cheaper option. Supplying the missing value changed the optimum to 110. Make uncertainty explicit and cross-check with an independently filtered reference.
4. **Keep the Step 3 purchase proposal path disabled.** In the procurement workspace, `services/core/internal/copilot/research_tools.go:199,273` supplies fixed minimums, priority and shelf-life eligibility. `services/core/internal/procurement/weekly_optimizer.go:644–657,776–793` can produce packet total 190 versus line sum 180 for a split allocation. `services/ai/pharmamatch/copilot/research_graph.py:447,464,520` can form a preview before verification. Require evidence-backed constraints, consistent discount allocation and pre-preview verification. Resolve migration 0014 collision before integration.
5. **Isolate provider and UI experiments.** `services/ai/pharmamatch/providers/model_gateway.py` owns validation and budgets. The WIP `llm_client.py` handles transport. Reconcile retries and metering before enabling it. `copilot/real_agent.py` introduces an alternate tool loop that needs parity tests with the existing graph, confirmation and evidence controls. `scripts/ocr_bridge/server.py` serves OCR and `providers/ocr_client.py` calls it. Document parsing owns evidence extraction. Preserve this distinction until parity is measured. Check job ID versus entity filtering and regenerate the matching SQL bindings together. Review chart aggregation and scoped queries before taking the remaining UI.
6. **Close release evidence gaps.** Rerun any blocked or failed checks below the release gate using a clean image build and adequate disk, then obtain independent approval on the exact candidate. Coverage of apply and procurement in Go alone is low. Preserve endpoint assertions for tenant scope, stale revisions, duplicate approval denial and idempotency. Keep the release checklist pending.
