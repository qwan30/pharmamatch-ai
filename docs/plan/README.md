# PharmaMatch AI: Master Planning & CI/CD Suite (`docs/plan/`)

> **WP01-WP12 local implementation verified, 14 December 2026** | Handoffs [13-wp01](./13-wp01-handoff.md) through [24-wp12](./24-wp12-handoff.md). All 8 local browser journeys (`vi` + Copilot `en`) and same-revision post-pagination test suites pass (`MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false`). External gates remain open: `AT-38` (human-labeled dataset + `MODEL_MODE=real`), external Langfuse, manual WCAG 2.2 AA audit, hosted CI, and cloud deployment.
> **Target Role Alignment:** Buymed (`thuocsi.vn`) Applied AI Engineer (Ho Chi Minh City).
> **Engineering Standard:** Lauren Tan (`@poteto`) Poteto 5-Layer Pyramid + OpenClaw-inspired Smart Preflight CI/CD + `spec (5).md` Full-Release Specification + `design (2).md` BuyOps Visual Baseline.

---

## Current buyer workflow

[Procurement intelligence, impact, weekly planning and local integration](28-procurement-intelligence.md) maps P2–P5 to the buyer workflow.

[Admin AI traces](27-ai-observability.md) covers the job timeline, redacted evidence, usage and recovery.

[Matching reliability and document extraction](26-p0-reliability.md) covers financial evidence, identity conflicts and review corrections.

[Budgeted sourcing and reconciliation](25-buyer-sourcing.md) extends WP06–WP08 with verified quote evidence, request-level budget checks and a linked browser and API journey.

## 1. Document Precedence & Boundaries

1. **Business Logic, APIs, Security & Invariants Authority:** [`docs/spec (5).md`](../spec%20(5).md) (M01-M10, X01, INV-01..INV-14, WP01-WP12, AT-01..AT-40, ADR-0001..ADR-0012).
2. **Visual Design, Tokens & Interaction Authority:** [`docs/design (2).md`](../design%20(2).md) supersedes the earlier visual palette/typography defaults in `spec (5).md` §14.1 (Warm Minimal BuyOps `#FAF8F4` ivory rail, `#FFFFFF` canvas, `#414F41` olive primary, `#207A17` WCAG AA approve green, `#5942A6` AI proposal accent) while preserving all routes, states, and safety gates in `spec (5).md`.
3. **Target Job Alignment Reference:** [`docs/Buymed_Applied_AI_Engineer_JD.md`](../Buymed_Applied_AI_Engineer_JD.md) enriched with live public Buymed postings (`measured` 2026-12-12).
4. **Portfolio Ethics Boundary:** `PharmaMatch AI` is an independent, 100% synthetic B2B pharmaceutical procurement portfolio project. It does not reuse Buymed/BuyOps branding, proprietary APIs, internal endpoints, or real commercial/patient data.

---

## 2. Plan Suite Navigation Index

For the proposed data track alongside WP04, start with the [integration plan](./data-pipeline-plan.md), [Golden Dataset protocol](./golden-dataset-plan.md) and [acceptance matrix](./data-pipeline-acceptance.md). The current scope remains synthetic.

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
| 08 | [08-verification-audit-report.md](./08-verification-audit-report.md) | Human Pilot, Auditor | Multi-pass execution log of `verify_plan_and_cicd.py`, independent adversarial reviews, Pass 4 remediation of [09-plan-review.md](./09-plan-review.md), and scoped local vs hosted evidence |
| 09 | [09-plan-review.md](./09-plan-review.md) | Independent Reviewer | Pre-WP01 implementation readiness review (13 findings: 6 High, 6 Medium, 1 Low); excluded from authoritative traceability coverage counts |
| 10 | [10-plan-recheck.md](./10-plan-recheck.md) | Reviewer | Second review and remaining release blockers |
| 11 | [11-wp01-implementation-instructions.md](./11-wp01-implementation-instructions.md) | Foundation team | WP01 entry checks, service contracts and warehouse acceptance tests |
| 12 | [12-frontend-handoff.md](./12-frontend-handoff.md) | Frontend and integration teams | Local UI walkthrough, verification results and next steps |
| 13 | [13-wp01-handoff.md](./13-wp01-handoff.md) | Engineering and verification | WP01 startup, access, local evidence and merge gates |
| 14 | [14-wp02-handoff.md](./14-wp02-handoff.md) | Engineering and verification | Connected catalog, import recovery, offers, evidence and WP03 instructions |
| 15 | [15-wp03-handoff.md](./15-wp03-handoff.md) | Engineering and verification | Durable async jobs, outbox dispatcher, lease fencing and quarantine sandbox |
| 16 | [16-wp04-handoff.md](./16-wp04-handoff.md) | Engineering and verification | Document ingestion, Docling/OCR routing, DocumentIR and AI token budgets |
| 17 | [17-wp05-handoff.md](./17-wp05-handoff.md) | Engineering and verification | Pharmaceutical normalization, hybrid matching, G01-G11 parity and Qdrant indexes |
| 18 | [18-wp06-handoff.md](./18-wp06-handoff.md) | Engineering and verification | HITL Review Center concurrency, zero-override guard and quote apply |
| 19 | [19-wp07-handoff.md](./19-wp07-handoff.md) | Engineering and verification | Purchase requests, split sourcing, SoD approvals and simulated dispatch |
| 20 | [20-wp08-handoff.md](./20-wp08-handoff.md) | Engineering and verification | Receiving, FEFO lot ledger, three-way invoice reconciliation and PO close |
| 21 | [21-wp09-handoff.md](./21-wp09-handoff.md) | Engineering and verification | Bounded LangGraph Copilot, 10 typed tools and confirmed draft proposals |
| 22 | [22-wp10-handoff.md](./22-wp10-handoff.md) | Engineering and verification | Connected dashboards, fenced CSV/XLSX exports, bilingual i18n and SSE reconnect |
| 23 | [23-wp11-handoff.md](./23-wp11-handoff.md) | Applied AI and verification | Data pipeline, 8-method stub comparison, k6 load benchmark and AT-38 gates |
| 24 | [24-wp12-handoff.md](./24-wp12-handoff.md) | DevOps and release engineering | Observability, 10 non-root release images, AT-37 restore drills and preflight |

---

## 3. Live CI/CD & Deterministic Verification Surface

This repository already ships working Day-0 GitHub Actions pipelines and local validation scripts:

- [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml): OpenClaw-inspired smart preflight, draft-aware PR cancellation, `main` parity-slot coalescing, 40-char SHA-pinned actions (`aquasecurity/trivy-action` `v0.36.0`), progressive polyglot stripes (Go, Python, Next.js, Contracts, Integration, E2E/Eval Smoke), and single `ci-verdict` branch-protection aggregator.
- [`.github/workflows/evaluation.yml`](../../.github/workflows/evaluation.yml): Manual and weekly scheduled M09 Golden Dataset evaluation and Clopper-Pearson 95% statistical release gate (`environment: ai-eval` gated for real providers; release-gating runs require `model_mode=real`, `split=test`, `eval_suite=all`; PR deterministic `MODEL_MODE=stub` smoke runs inside `ci.yml`).
- [`.github/workflows/deploy.yml`](../../.github/workflows/deploy.yml): Strict release-tag filter (`v*.*.*` + `!v*-*`), fail-closed `--strict-release` preflight, H5 real-model evaluation evidence gate, immutable `@sha256` 10-service image builds, CycloneDX SBOM, provenance attestation, Trivy scan, Workload Identity Federation GCP staging deploy producing a verified 10-service `staging-release-manifest.json`, and manual-approval production-demo promotion with service-by-service rendered image verification.
- [`.github/workflows/verification-factory.yml`](../../.github/workflows/verification-factory.yml): Scheduled Poteto Software Factory drift audit and runnable phased `verify-pharmamatch` Feature Map runner (`--enabled` during `WP01`-`WP10`, `all` once all 8 journeys land).
- [`scripts/ci/preflight.py`](../../scripts/ci/preflight.py): Diff-scope + runnable-manifest lane router (`has_eval_data` vs `has_eval_smoke` vs `has_eval_full`, phased `verify-pharmamatch`, fail-closed `activation_errors`, and fail-closed `--strict-release`).
- [`scripts/ci/release_gate.py`](../../scripts/ci/release_gate.py): Deterministic H5 evaluation evidence validator, M2 calibrated-subset Clopper-Pearson gate, and H6 10-service staging manifest builder/validator + rendered K8s image verifier.
- [`scripts/ci/verify_plan_and_cicd.py`](../../scripts/ci/verify_plan_and_cicd.py): 7-gate deterministic validator enforcing 40-char SHA action pinning, preflight & release-gate self-tests, plan completeness/Mermaid/links, authoritative mapping tables (excluding review/audit reports), privacy/secret hygiene, and byte-exact SHA256 integrity against [`scripts/ci/original-inputs.sha256`](../../scripts/ci/original-inputs.sha256).

---

## 4. Quick-Start Verification Commands

Run locally at any time before committing or starting WP01:

```bash
# 1. Inspect the current preflight lane matrix
python scripts/ci/preflight.py

# 2. Run the full 7-gate deterministic Plan + CI/CD verification suite
python scripts/ci/verify_plan_and_cicd.py
```

When transitioning from planning to implementation, start at **WP01** in [03-work-packages-execution-roadmap.md](./03-work-packages-execution-roadmap.md) and install the `<150`-line root `AGENTS.md` template from [02-poteto-agentic-architecture.md](./02-poteto-agentic-architecture.md).
