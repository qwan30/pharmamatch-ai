# PharmaMatch AI: Master Planning & CI/CD Suite (`docs/plan/`)

> **Status (`measured`, 2026-12-12):** Planning & CI/CD bootstrap phase active. Zero application code (`apps/web`, `services/core`, `services/ai`, `db/migrations`) has been written yet by design; all GitHub Actions pipelines and deterministic plan/CI validators are live and verified on Day 0.
> **Target Role Alignment:** Buymed (`thuocsi.vn`) Applied AI Engineer (Ho Chi Minh City).
> **Engineering Standard:** Lauren Tan (`@poteto`) Poteto 5-Layer Pyramid + OpenClaw-inspired Smart Preflight CI/CD + `spec (5).md` Full-Release Specification + `design (2).md` BuyOps Visual Baseline.

---

## 1. Document Precedence & Boundaries

1. **Business Logic, APIs, Security & Invariants Authority:** [`docs/spec (5).md`](../spec%20(5).md) (M01-M10, X01, INV-01..INV-14, WP01-WP12, AT-01..AT-40, ADR-0001..ADR-0012).
2. **Visual Design, Tokens & Interaction Authority:** [`docs/design (2).md`](../design%20(2).md) supersedes the earlier visual palette/typography defaults in `spec (5).md` §14.1 (Warm Minimal BuyOps `#FAF8F4` ivory rail, `#FFFFFF` canvas, `#414F41` olive primary, `#207A17` WCAG AA approve green, `#5942A6` AI proposal accent) while preserving all routes, states, and safety gates in `spec (5).md`.
3. **Target Job Alignment Reference:** [`docs/Buymed_Applied_AI_Engineer_JD.md`](../Buymed_Applied_AI_Engineer_JD.md) enriched with live public Buymed postings (`measured` 2026-12-12).
4. **Portfolio Ethics Boundary:** `PharmaMatch AI` is an independent, 100% synthetic B2B pharmaceutical procurement portfolio project. It does not reuse Buymed/BuyOps branding, proprietary APIs, internal endpoints, or real commercial/patient data.

---

## 2. Plan Suite Navigation Index

Read in numerical order for a complete architecture-to-interview briefing, or jump directly to the module you need:

| # | Document | Primary Owner / Audience | Core Contents |
|---|---|---|---|
| 00 | [00-master-executive-plan.md](./00-master-executive-plan.md) | Human Pilot, Lead Agent | Vision, Scope Lock, System Topology, `M01..M10 + X01`, `INV-01..INV-14`, `ADR-0001..ADR-0012`, Definition of Done |
| 01 | [01-buymed-company-and-jd-alignment.md](./01-buymed-company-and-jd-alignment.md) | Candidate, Product/AI Strategist | Live Buymed (`thuocsi.vn` / `Circa`) intelligence, generalized SEA B2B pharma domain pain points, 1-to-1 Applied AI JD mapping |
| 02 | [02-poteto-agentic-architecture.md](./02-poteto-agentic-architecture.md) | Lead Agent, Repo Maintainer | Poteto 5-Layer Pyramid (`Layer 01`..`Layer 05`), correctness-by-construction types, deterministic guardrails, `<150`-line `AGENTS.md`, SLP agent topology |
| 03 | [03-work-packages-execution-roadmap.md](./03-work-packages-execution-roadmap.md) | Lead & Peer Coding Agents | Full-release `WP01`-`WP12` DAG, parallel Git worktree grants, DB/API contracts, `AT-01..AT-40` mapping, Lauren Tan Agentic Prompts |
| 04 | [04-ui-ux-design-and-feature-map.md](./04-ui-ux-design-and-feature-map.md) | Frontend Agent, QA/Verification | BuyOps screenshot calibration, WCAG 2.2 AA CSS token guardrails, route layouts, user-centric `verify-pharmamatch` Feature Maps |
| 05 | [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md) | Verification Agent, Reviewer | Two-tier closed re-check loop, TLA+/Statechart & Hypothesis/Go-fuzz invariants, M09 Golden Dataset Clopper-Pearson release gates |
| 06 | [06-cicd-and-devops-blueprint.md](./06-cicd-and-devops-blueprint.md) | DevOps/CI Maintainer | OpenClaw-inspired GitHub Actions (`ci.yml`, `evaluation.yml`, `deploy.yml`, `verification-factory.yml`), smart `preflight.py`, GCP promotion |
| 07 | [07-career-portfolio-execution-playbook.md](./07-career-portfolio-execution-playbook.md) | Candidate (Job Application) | Evidence-based CV templates, GitHub README blueprint, 8-step live demo script, 10 senior Applied AI interview deep-dives |
| 08 | [08-verification-audit-report.md](./08-verification-audit-report.md) | Human Pilot, Auditor | Multi-pass execution log of `verify_plan_and_cicd.py`, independent adversarial review findings, fixes, and final pass evidence |

---

## 3. Live CI/CD & Deterministic Verification Surface

This repository already ships working Day-0 GitHub Actions pipelines and local validation scripts:

- [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml): OpenClaw-inspired smart preflight, draft-aware PR cancellation, `main` parity-slot coalescing, progressive polyglot stripes (Go, Python, Next.js, Contracts, Integration, E2E/Eval Smoke), and single `ci-verdict` branch-protection aggregator.
- [`.github/workflows/evaluation.yml`](../../.github/workflows/evaluation.yml): Manual and weekly scheduled M09 Golden Dataset evaluation and Clopper-Pearson 95% statistical release gate (`environment: ai-eval` gated for real providers; PR deterministic `MODEL_MODE=stub` smoke runs inside `ci.yml`).
- [`.github/workflows/deploy.yml`](../../.github/workflows/deploy.yml): Fail-closed `--strict-release` preflight, immutable `@sha256` multi-service image builds, CycloneDX SBOM, provenance attestation, Trivy scan, Workload Identity Federation GCP staging deploy, and manual-approval production-demo promotion.
- [`.github/workflows/verification-factory.yml`](../../.github/workflows/verification-factory.yml): Scheduled Poteto Software Factory drift audit and `verify-pharmamatch` Feature Map runner.
- [`scripts/ci/preflight.py`](../../scripts/ci/preflight.py): Diff-scope + manifest-presence lane router (fails closed on `--strict-release` until full stack exists).
- [`scripts/ci/verify_plan_and_cicd.py`](../../scripts/ci/verify_plan_and_cicd.py): 7-gate deterministic validator checking workflow YAML security, preflight self-tests, plan completeness/Mermaid/links, full `M01..M10`/`INV-01..14`/`WP01..12`/`AT-01..40`/`ADR-0001..12` traceability, privacy/secret hygiene, and original file integrity.

---

## 4. Quick-Start Verification Commands

Run locally at any time before committing or starting WP01:

```bash
# 1. Inspect current preflight lane matrix (Day-0 plan mode)
python scripts/ci/preflight.py

# 2. Run the full 7-gate deterministic Plan + CI/CD verification suite
python scripts/ci/verify_plan_and_cicd.py
```

When transitioning from planning to implementation, start at **WP01** in [03-work-packages-execution-roadmap.md](./03-work-packages-execution-roadmap.md) and install the `<150`-line root `AGENTS.md` template from [02-poteto-agentic-architecture.md](./02-poteto-agentic-architecture.md).
