# Browser verification evidence

Revision `fbe5d1d7c3116ece6ed400620f1bd2971b55f4cc`. Evidence source: `canonical live verifier outputs under artifacts/verify`.
Evidence binding: HEAD-pinned canonical verifier artifacts with source_worktree_digest=fe83df4887d7ac84bf9b785d736dc65c5c365fd13061f588cb5ee054fcef6df0; worktree_dirty=true; digest excludes generated artifacts.

Recorded scope summary: 8/8 HEAD-pinned scopes passed.

| scope | status | passed_steps | step_count | path |
|---|---|---|---|---|
| auth-and-tenant-isolation | passed | 8 | 8 | artifacts/verify/auth-and-tenant-isolation/test-results.json |
| catalog-and-indexing | passed | 10 | 10 | artifacts/verify/catalog-and-indexing/test-results.json |
| document-ingestion-ocr | passed | 7 | 7 | artifacts/verify/document-ingestion-ocr/test-results.json |
| entity-resolution-review | passed | 5 | 5 | artifacts/verify/entity-resolution-review/test-results.json |
| procurement-copilot-and-ai-ops | passed | 10 | 10 | artifacts/verify/procurement-copilot-and-ai-ops/test-results.json |
| procurement-sourcing-approvals | passed | 5 | 5 | artifacts/verify/procurement-sourcing-approvals/test-results.json |
| receiving-lots-inventory | passed | 6 | 6 | artifacts/verify/receiving-lots-inventory/test-results.json |
| three-way-invoice-reconcile | passed | 6 | 6 | artifacts/verify/three-way-invoice-reconcile/test-results.json |

A failed or incomplete scope is retained as evidence and is not counted as a pass.

## Artifact consistency

Status: `consistent`. Mismatches by scope: `{}`. The explicit ledger preserves the earlier bounded run, while mutable top-level verifier files may be replaced by later reruns.

## Limitations

- The verifier exercises the current worktree against an isolated synthetic stack while the Git revision remains HEAD.
- The source digest excludes generated artifacts under artifacts/ and does not create a clean immutable release binding when the worktree is dirty.
- AT-38 remains a deferred pending release-checklist scenario and is not counted as a completed M09 evaluation.
- Provider, external holdout, real-user, Neptune, hosted CI, and staging deployment evidence were not measured.

## Recording contract

Required-field status: `complete`. The required per-journey recording fields are present in each verifier artifact. Missing fields by scope: `{}`.
