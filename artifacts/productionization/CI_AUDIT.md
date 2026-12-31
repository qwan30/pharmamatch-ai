# CI and hosted-observation audit

Generated `2026-12-30T22:02:46Z` for branch `chore/pharmamatch-productionization-audit`.
This records repository workflow configuration and a bounded read-only PR observation. It does not establish hosted CI for the current branch.

| Workflow | Path | Concurrency | Explicit permissions |
|---|---|---|---|
| CI | `.github/workflows/ci.yml` | present | present |
| Build, Attest & Deploy | `.github/workflows/deploy.yml` | present | present |
| AI Evaluation & Calibration Gate | `.github/workflows/evaluation.yml` | present | present |
| Verification Factory & Re-Check Loop | `.github/workflows/verification-factory.yml` | present | present |

- Hosted observation command: `gh pr status --json number,state,url,headRefName,baseRefName` returned `0`.
- Current branch PR observed: `False`.
- Hosted CI evidence: not observed for current branch.
- No workflow was bypassed, disabled, or force-merged by this audit.
