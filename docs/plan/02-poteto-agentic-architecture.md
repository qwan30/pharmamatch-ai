# 02. Poteto 5-Layer Agentic Engineering Architecture for PharmaMatch AI

> **Repository:** `pharmamatch-ai` | **Status:** `target` implementation architecture | **Date:** 2026-12-12  
> **Primary Authority:** [spec (5).md](../spec%20%285%29.md) (business logic, API contracts, invariants `INV-01`..`INV-14`, `ADR-0001`..`ADR-0012`)  
> **Visual Authority:** [design (2).md](../design%20%282%29.md) (supersedes `spec (5).md` §14.1 visual palette and typography defaults)  
> **Companion Plan Docs:** [03-work-packages-execution-roadmap.md](./03-work-packages-execution-roadmap.md) | [04-ui-ux-design-and-feature-map.md](./04-ui-ux-design-and-feature-map.md) | [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md)

This document maps Lauren Tan's (`@poteto` / `pstack`) **5-Layer Poteto Pyramid** and **Software Factory** engineering discipline onto the full-release **PharmaMatch AI** architecture (`Go Core + Python FastAPI/Celery/LangGraph AI + Next.js App Router Web + PostgreSQL RLS + Qdrant + Redis Broker/Cache + MinIO/GCS`). Every architectural claim is labeled `target` (design requirement not yet benchmarked), `inferred` (derived from `spec (5).md` and `pstack` mechanics), or `measured` (populated only after real execution).

---

## 1. The Poteto 5-Layer Pyramid Mapped to PharmaMatch AI

Prompt instructions fail under long context windows and multi-agent fan-out (`inferred`). The Poteto Pyramid pushes invariant enforcement downward: into types and directory boundaries first (`Layer 01`), deterministic static checks second (`Layer 02`), real-surface runtime/formal/eval verification third (`Layer 03`), minimal prose fourth (`Layer 04`), and human architectural review at the apex (`Layer 05`).

```mermaid
flowchart TD
    L5["Layer 05: Human Review and SLP Software Factory (Irreversible Gates, Architecture, Release Approval)"]
    L4["Layer 04: Token-Budgeted Prose (AGENTS.md under 150 lines, Scoped Prompts, Decision Logs)"]
    L3["Layer 03: Runtime, Formal, and AI Eval Verification (verify-pharmamatch CLI, TLA+ Specs, M09 Golden Gates)"]
    L2["Layer 02: Deterministic Guardrails (golangci-lint, pyright strict, AST Guards, OpenAPI/Vector Parity, RLS DDL Lint, Gitleaks/OSV/Trivy)"]
    L1["Layer 01: Codebase as Memory (Monorepo Ownership, VndAmount, TenantTx, FenceToken, IdentityGateVerdict, ActionProposal)"]

    L5 --> L4
    L4 --> L3
    L3 --> L2
    L2 --> L1
```

### Layer-by-Layer Architecture Mapping (`target`)

| Pyramid Layer | Poteto Principle | PharmaMatch AI Structural Realization | Primary Defect Class Eliminated |
|---|---|---|---|
| **Layer 01: Codebase as Memory** | `Model the Domain`, `Type System Discipline`, `Boundary Discipline`, `Foundational Thinking` | Exact monorepo ownership (`services/core`, `services/ai`, `apps/web`, `contracts/`, `db/migrations/`), branded domain types (`VndAmount`, `TenantTx`, `FenceToken`, `IdentityGateVerdict`, `ActionProposal`), zero direct business SQL access from `services/ai`. | Cross-tenant IDOR, float money rounding bugs, stale worker overwrites, unsafe auto-match commits, implicit LLM writes. |
| **Layer 02: Deterministic Guardrails** | `Encode Lessons in Structure`, `Build the Lever`, `Subtract Before You Add` | Zero-token CI and pre-commit checks: Go (`gofmt`, `golangci-lint`, `sqlc`, import boundaries, float-money ban), Python (`ruff`, `pyright --strict`, AST no-`eval`/no-direct-DB, Pydantic `extra="forbid"`), Web (`tsc --noEmit`, ESLint no-`any`, CSS hex ban, tenant-keyed TanStack Query), Contracts (OpenAPI 3.1 drift, Go/Python `shared-test-vectors.jsonl` parity), DB (composite `(tenant_id, id)` FKs, `FORCE ROW LEVEL SECURITY`, `CHECK` constraints), Security (`gitleaks`, `osv-scanner`, `trivy`). | Silent contract drift, hardcoded hex UI sprawl, unvalidated AI payloads, missing RLS predicates, leaked secrets, vulnerable lockfiles. |
| **Layer 03: Runtime, Formal & Eval Verification** | `Prove It Works`, `Test Behavior Not Implementation`, `Explain the Number` | `verify-pharmamatch` Feature Map CLI over real Compose infra, TLA+/Statechart model checks for Outbox/Lease-Fence, PO/Stock Ledger, and Action Proposals, Hypothesis/Go fuzzing, and M09 frozen held-out Golden Dataset statistical gates (`Clopper-Pearson 95% LCB >= 99.5%`, `0` critical unsafe auto-matches). | Proxy-only green unit tests, concurrency races, over-receipt, double billing, uncalibrated precision claims, mocked AI illusions. |
| **Layer 04: Token-Budgeted Prose** | `Guard the Context Window`, `Minimize Reader Load`, `Laziness Protocol` | Repo-root `AGENTS.md` capped strictly under 150 lines, versioned prompt templates in `services/ai/prompts/`, ADRs (`ADR-0001`..`ADR-0012`), and strict Prose vs. Code/Tools boundary so repeated mistakes graduate out of prose into Layer 02. | Prompt bloat, agent instruction amnesia, contradictory markdown plans, wasted context budget. |
| **Layer 05: Human Review & SLP Factory** | `Human Sovereignty`, `Outcome-Oriented Execution`, `Attack the Premise` | 5-stage adoption ladder (`Single Agent` -> `Feedback Loop` -> `Parallel Worktrees` -> `SLP Orchestration` -> `Software Factory`), Lead/Peer/Independent Verifier topology, distinct model tiers, and mandatory human sign-off on irreversible actions (`CALIBRATED_AUTO_ENABLED=true`, prod deploys, schema drops). | Self-approved agent regressions, runaway retry loops ("Parachute on a Bicycle"), unreviewed release risk. |

---

## 2. Layer 01: Codebase as Memory (Correctness by Construction)

Layer 01 makes the repository layout and type system carry architectural memory so an agent opening any file immediately hits compiler errors when attempting an illegal cross-boundary action (`target`).

### 2.1 Monorepo Layout (`spec.md` §20 Merged with Agentic Verification Infrastructure)

This tree merges the authoritative layout in `spec (5).md` §20 with `.agents/skills/verify-pharmamatch/` (mirrored/symlinked at `.cursor/skills/verify-pharmamatch/` for IDE compatibility), `tools/architecture-lint/`, and `formal/`.

```text
pharmamatch-ai/
├── AGENTS.md                                  # Layer 04: <150-line operational contract
├── README.md
├── LICENSE
├── Makefile                                   # Unified entrypoints (bootstrap, up, lint, test, eval)
├── compose.yaml                               # Local full-stack + observability profiles
├── .env.example                               # Non-secret template; .env gitignored
├── .agents/
│   └── skills/
│       └── verify-pharmamatch/                # Layer 03: Repo-local Feature Map CLI skill
│           ├── SKILL.md                       # Skill protocol & evidence bundle contract
│           ├── features/                      # 8 user-journey feature cards (*.md)
│           └── scripts/                       # launch.ts, seed.ts, verify.ts, cleanup.ts
├── .cursor/
│   └── skills/
│       └── verify-pharmamatch -> ../../.agents/skills/verify-pharmamatch
├── .github/
│   ├── CODEOWNERS                             # Day-0 governance ownership across CI, contracts, AI, infra
│   ├── dependabot.yml                         # Day-0 weekly grouped Actions/ecosystem updates
│   └── workflows/
│       ├── ci.yml                             # Layer 02 + deterministic Layer 03 progressive PR gates
│       ├── evaluation.yml                     # M09 held-out eval + statistical gate check
│       ├── deploy.yml                         # Immutable digest build, SBOM, WIF staging/demo deploy
│       └── verification-factory.yml           # Loop A + Loop B scheduled autonomous verification
├── tools/
│   └── architecture-lint/                     # Layer 02: Custom structural guardrails
│       ├── go_boundaries.go                   # Handler/usecase/repo + float64 money ban
│       ├── py_ast_guard.py                    # Ban eval/exec/direct business SQL/extra!=forbid
│       ├── web_token_guard.mjs                # Ban raw hex colors + enforce tenant query keys
│       └── rls_ddl_lint.py                    # Verify tenant_id, composite FKs, FORCE RLS
├── formal/                                    # Layer 03B: TLA+ and Statechart specifications
│   └── tla/
│       ├── JobOutboxLeaseFencing.tla          # Outbox + monotonic lease fence safety/liveness
│       ├── ProcurementStockLedger.tla         # Allocation + atomic stock ledger invariants
│       └── CopilotActionProposal.tla          # At-most-once proposal confirmation state machine
├── apps/web/                                  # Next.js App Router, TS strict, Tailwind, shadcn/ui
│   ├── app/(auth)/
│   ├── app/(workspace)/
│   ├── components/{catalog,documents,review,procurement,inventory,copilot,ui}/
│   ├── lib/{api,auth,query,i18n}/
│   ├── styles/tokens.css                      # Single source of truth for Design System hex values
│   └── tests/
├── services/core/                             # Go Core API + Outbox Dispatcher + Seed CLI
│   ├── cmd/{api,dispatcher,seed}/
│   ├── internal/{auth,tenant,catalog,supplier,document,matching,review}/
│   ├── internal/{purchase,receiving,inventory,invoice,copilot}/
│   ├── internal/{jobs,outbox,audit,reporting,config,observability}/
│   ├── internal/platform/{db,money,identity,storage,cache,ai_client}/
│   ├── queries/                               # sqlc SQL definitions (parameterized only)
│   ├── go.mod
│   ├── go.sum
│   └── tests/integration/
├── services/ai/                               # Python 3.11+ FastAPI + Celery + LangGraph
│   ├── app/{main.py,config.py,dependencies.py,routers/}
│   ├── pharmamatch/{contracts,parsers,ocr,extraction,normalization}/
│   ├── pharmamatch/{retrieval,rerank,matching,calibration,indexing}/
│   ├── pharmamatch/{graphs,tools,providers,workers,observability,eval}/
│   ├── prompts/{extract_header,extract_rows,classify_document,copilot_route,copilot_answer}/
│   ├── model-manifest.json                    # Pinned HuggingFace/OCR revisions + SHA256 + licenses
│   ├── pyproject.toml
│   ├── uv.lock
│   └── tests/
├── contracts/                                 # Cross-language schema & rule truth
│   ├── openapi/{core.yaml,internal.yaml,ai.yaml}
│   ├── schemas/{document-ir,match-result,events,tools}/
│   ├── identity-rules/{policy-v1.json,shared-test-vectors.jsonl}
│   └── generated/{typescript,go,python}/      # Machine-generated only; CI drift-checked
├── db/migrations/                             # Single authoritative goose SQL migration root
├── datasets/
│   ├── generator/
│   ├── manifests/                             # Frozen split manifests + SHA256 checksums
│   ├── fixtures/{catalog,documents,matching,copilot,security}/
│   └── README.md
├── evaluation/{configs,scripts,reports}/
├── infra/
│   ├── docker/
│   ├── terraform/{modules,environments}/
│   ├── k8s/{base,overlays}/
│   └── observability/{collector,dashboards,alerts}/
├── scripts/
│   ├── ci/{preflight.py,release_gate.py,verify_plan_and_cicd.py,original-inputs.sha256} # Day-0 progressive CI router, H5/H6 release gate & 7-gate validator
│   └── {bootstrap,seed,smoke,backup,restore}/
├── tests/{e2e,contract,load,fault-injection,security}/
└── docs/{architecture,adr,runbooks,demo,api,plan}/
```

### 2.2 Correctness-by-Construction Domain Types (`target`)

Illegal domain states are rejected at compile time or boundary parse time rather than checked defensively in scattered `if` statements (`INV-01`..`INV-14`).

| Domain Type | Location | Structural Guarantee | Enforced Invariants & ADRs |
|---|---|---|---|
| `VndAmount` & `TaxBps` | `services/core/internal/platform/money/` | Branded `int64` minor-unit VND integer (`1` = 1 VND) with checked overflow (`Add`, `Sub`, `MulQty`), half-up integer tax rounding (`(net*bps + 5000)/10000`), and largest-remainder proportional line allocation. Serializes as JSON decimal string; forbids `float32`/`float64` across all monetary packages. | `INV-05`, `INV-06`, `ADR-0012` |
| `TenantTx` | `services/core/internal/platform/db/` | Unexported transaction wrapper created exclusively by `WithTenantTx(ctx, pool, verifiedAuthCtx, fn)`. Executes `SET LOCAL ROLE pharmamatch_app` (`NO BYPASSRLS`) and `SELECT set_config('app.current_tenant_id', $1, true)` atomically inside the transaction, binding the tenant UUID strictly from verified membership (never `SET LOCAL ... = $1`, which fails in PostgreSQL with `42601`). Every tenant repository method signature requires `*TenantTx`, never `*pgxpool.Pool` or raw `pgx.Tx`. | `INV-10`, `ADR-0009` |
| `FenceToken` & `LeaseClaim` | `services/core/internal/jobs/` | Branded `uint64` monotonic counter paired with `WorkerInstanceID` and `LeaseUntil`. Both lease renewal (`heartbeat`) and completion (`complete`) lock the job row first (`SELECT ... FROM jobs WHERE id = $1 FOR UPDATE`), then compare `lease_until > clock_timestamp()` (live database clock, never `now()`, which PostgreSQL freezes at transaction start) alongside `fence_token = $2 AND lease_owner = $3 AND state = 'RUNNING' AND run_id = $4 AND input_hash = $5`. Expired lease or mismatch returns typed `ErrStaleFence` (`409 STALE_FENCE`) with zero output, next-stage job, or outbox writes, even before the reconciler advances `fence_token`. | `INV-04`, `ADR-0003` |
| `IdentityGateVerdict` & `AllGatesPassedProof` | `services/core/internal/platform/identity/` + `services/ai/pharmamatch/matching/` | Closed enum `PASS \| UNKNOWN \| CONFLICT \| NOT_APPLICABLE` evaluated across all 11 gates `G01`..`G11`. The `NewAutoMatchDecision` and `NewManualMatchDecision` constructors accept ONLY an unexported `AllGatesPassedProof` produced when every required gate is `PASS` (or explicitly `NOT_APPLICABLE` by category policy). A `CONFLICT` or `UNKNOWN` candidate cannot construct an accepted decision. | `INV-01`, `INV-02`, `INV-12`, `INV-14`, `ADR-0004`, `ADR-0007` |
| `ActionProposal` | `services/core/internal/copilot/` | Immutable struct storing `TenantID`, `ActorID`, `ActionType` (`CREATE_PO_DRAFT`), `ArgsHash`, `ExpectedRevisions` (SKU + Offer revision IDs), `Nonce`, `ExpiresAt` (5 min TTL), `Version`, and closed state enum `PENDING_CONFIRMATION \| CONSUMED \| EXPIRED \| CANCELLED \| STALE`. Confirmation executes a single SQL transaction validating actor membership, current revisions, `If-Match` version, and idempotency key before creating a `DRAFT` PO only. | `INV-03`, `INV-11`, `INV-13`, `ADR-0008` |

#### Reference Boundary Signatures (Go Core Contract, `target`)

```go
// services/core/internal/platform/money/vnd.go
type VndAmount int64
type TaxBps int32 // 0..10000 (e.g., 500 = 5.00%)

func (a VndAmount) MulPacks(qty PositivePacks) (VndAmount, error) // checked int64 overflow
func (a VndAmount) TaxHalfUp(bps TaxBps) (VndAmount, error)       // exact big.Int intermediate

// services/core/internal/platform/db/tenant_tx.go
type TenantTx struct { tx pgx.Tx; tenantID TenantID; actorID ActorID }
// Inside tx: SET LOCAL ROLE pharmamatch_app; SELECT set_config('app.current_tenant_id', $1, true)
func WithTenantTx(ctx context.Context, pool *pgxpool.Pool, auth VerifiedAuth, fn func(*TenantTx) error) error

// services/core/internal/platform/identity/gates.go
type GateVerdict uint8 // GatePass, GateUnknown, GateConflict, GateNotApplicable
type AllGatesPassedProof struct { skuRevisionID UUID; rowRevisionID UUID; policyVersion string }
func VerifyAllGates(row NormalizedRow, sku CanonicalSKURevision, policy GatePolicy) (AllGatesPassedProof, []GateFailure, error)
```

### 2.3 Strict Service & Data Ownership Boundaries (`ADR-0001`, `ADR-0003`, `ADR-0009`)

PostgreSQL is the single source of business truth. Qdrant is a rebuildable retrieval projection. Redis Broker (`redis-broker`) is at-least-once transport, separated physically from `redis-cache`. **`services/ai` NEVER connects directly to business PostgreSQL tables**, has no PostgreSQL business credentials mounted in its runtime environment, and submits all stage commits, hydration lookups, copilot tool reads, and usage events exclusively through authenticated `/internal/v1/*` endpoints on `services/core`.

```mermaid
flowchart LR
    B["Browser (OIDC PKCE + HttpOnly Cookie)"] --> W["apps/web (Next.js BFF)"]
    W -->|"Public REST /api/v1 + SSE"| C["services/core (Go Core API)"]
    C -->|"TenantTx + FORCE RLS"| PG[("PostgreSQL (Authoritative Truth)")]
    C -->|"Signed URLs + Quarantined Blobs"| S[("MinIO / GCS")]
    C -->|"Tenant-Keyed Short-TTL Cache"| RC[("Redis Cache")]
    D["core-dispatcher (Go Outbox Relay)"] -->|"FOR UPDATE SKIP LOCKED"| PG
    D -->|"POST /internal/v1/tasks/publish"| AI["services/ai (FastAPI AI API)"]
    C -->|"POST /internal/v1/retrieval/search and copilot/turn"| AI
    AI -->|"Celery send_task"| RB[("Redis Broker")]
    RB --> WK["Celery Workers (scan, ocr, extract, match, index, general)"]
    WK -->|"File Bytes Only (No Network / No Creds)"| SB["Isolated Scanner and Parser Sandbox"]
    AI --> Q[("Qdrant (Private Vector Projection)")]
    AI --> MG["Model Gateway (OpenAI / Gemini)"]
    WK --> Q
    WK --> MG
    WK -->|"Authorized Signed Artifact I/O"| S
    WK -->|"Fenced /internal/v1/jobs/:id/{claim,heartbeat,complete,fail}"| C
    AI -->|"Delegated Actor /internal/v1/copilot/tools/:toolName"| C

    AI --x|"FORBIDDEN: No direct business SQL"| PG
    WK --x|"FORBIDDEN: No direct business SQL"| PG
    B --x|"FORBIDDEN: No direct AI, Qdrant, or Redis access"| AI
    D --x|"FORBIDDEN: Never hand-craft Celery Redis wire format"| RB
```

#### Component Ownership Matrix (`target`)

| Component | Authoritative Ownership | Strictly Forbidden Responsibilities |
|---|---|---|
| `apps/web` | UI rendering, BFF session cookie handling, CSRF/origin checks, form ergonomics, SSE projection proxy. | Business authorization authority, final VND money calculations, direct Python/Qdrant/Redis calls. |
| `services/core` (`api`) | OIDC token + membership verification, `TenantTx` RLS persistence, canonical SKU/PO/Receipt/Invoice state machines, Go hard-gate verifier, idempotency, audit ledger, public & internal OpenAPI contracts. | Running OCR, dense embeddings, cross-encoder reranking, or generative LLM prompts. |
| `services/core` (`dispatcher`) | SQL outbox polling (`FOR UPDATE SKIP LOCKED`), lease-expiry reconciliation, `PENDING` job redrive, simulated supplier dispatch scheduling. | Hand-crafting Celery JSON wire frames into Redis directly; invoking ML models. |
| `services/ai` (`ai-api`) | Internal retrieval orchestration, bounded LangGraph copilot execution, Celery publish bridge (`/internal/v1/tasks/publish`), provider gateway routing and rate/circuit control. | Direct PostgreSQL business table reads/writes, bypassing Go authz, mutating procurement state without user confirmation. |
| `services/ai` (`worker-scan`, `worker-ocr`, `worker-extract`, `worker-match`, `worker-index`, `worker-general`) | Isolated role-specific images: `worker-scan` holds only internal connections (Redis broker, signed Object Storage GET, Go Core `/internal/v1/jobs/*`) and hands quarantined file bytes to a separate network-isolated, credential-free scanner sandbox (magic MIME, AV, zip-bomb/expansion limits); `worker-ocr`, `worker-extract`, `worker-match`, `worker-index`, and `worker-general` run Docling/PaddleOCR/openpyxl parsing, schema-constrained extraction fallback, normalization/retrieval/rerank/proposal scoring, Qdrant generation indexing, and offline eval/exports. | Direct SQL writes, internet egress from `worker-scan`, mounting service credentials in the isolated scanner/parser sandbox, long-lived sleeping waits for human review, mutating canonical SKUs or approving POs. |

---

## 3. Layer 02: Deterministic Guardrails (Zero-Token Enforcement)

Following `Encode Lessons in Structure`, every rule verifiable statically or deterministically is encoded as a failing CI/pre-commit command (`make lint`, `make test`, `make test-security`) rather than repeated in prompts (`target`).

### 3.1 Master Guardrails Matrix (`target`)

| Domain / Stack | Deterministic Tool / Gate | Exact Rule Enforced | Prompt Reminder Eliminated |
|---|---|---|---|
| **Go Core (`services/core`)** | `gofmt -s -l .` & `golangci-lint` (`errcheck`, `govet`, `staticcheck`, `revive`, `depguard`, `exhaustive`) | Uniform formatting, zero unchecked errors, exhaustive switch on domain enums (`DocumentStatus`, `POStatus`, `GateVerdict`), strict package dependency direction (`handler -> usecase -> repo`; handlers cannot import `pgxpool`; domain cannot import `net/http` or `chi`). | "Remember to format Go, check all errors, and keep business logic out of HTTP handlers." |
| **Go Money & Concurrency** | `tools/architecture-lint/go_boundaries.go` + `go test -race ./...` | Fails build if `float32`/`float64` appears in `internal/purchase`, `internal/invoice`, `internal/supplier`, `internal/inventory`, or `internal/platform/money`; fails if any tenant repository function takes `*pgxpool.Pool` or raw `pgx.Tx` instead of `*db.TenantTx`; detects data races under concurrent Go tests. | "Never use floats for VND money and always set tenant RLS context before querying." |
| **Go SQL Access** | `sqlc compile` & `sqlc diff` | 100% parameterized SQL from `services/core/queries/`; bans string-formatted SQL queries; generated Go query structs verified clean via `git diff --exit-code`. | "Always use parameterized queries to prevent SQL injection." |
| **Python AI (`services/ai`)** | `ruff check` + `ruff format --check` + `pyright --strict` | Zero unused imports, strict static type checking across `pharmamatch/**` and `app/**`, explicit return types on all public functions and tool contracts. | "Keep Python types clean and consistent." |
| **Python AST Safety** | `tools/architecture-lint/py_ast_guard.py` | Fails build if `services/ai/` imports business DB drivers (`psycopg`, `psycopg2`, `asyncpg`, `sqlalchemy` outside explicitly isolated eval/checkpointer config), calls `eval`, `exec`, `pickle.loads`, `subprocess(..., shell=True)`, opens `openpyxl.load_workbook` without `read_only=True, data_only=True`, or defines a boundary `BaseModel` subclass missing `model_config = ConfigDict(extra="forbid")`. | "Do not connect Python to Postgres business tables, do not run Excel macros, and forbid extra fields in Pydantic schemas." |
| **TypeScript / Next.js (`apps/web`)** | `tsc --noEmit` + `eslint` (`@typescript-eslint/no-explicit-any: error`, `react/no-danger: error`) | Strict TypeScript (`strict`, `noUncheckedIndexedAccess`), zero `any`, zero `dangerouslySetInnerHTML`, zero secret env keys matching `NEXT_PUBLIC_.*(SECRET|KEY|TOKEN|PASSWORD)`. | "Do not use `any`, avoid raw HTML XSS, and keep secrets off the client." |
| **Design Tokens & Tenant Cache (`apps/web`)** | `tools/architecture-lint/web_token_guard.mjs` + custom ESLint rule | Bans raw hex literals (`#RRGGBB`, `#RGB`), `rgb()`, and `hsl()` inside `apps/web/app/**` and `apps/web/components/**` (hex values allowed ONLY inside `apps/web/styles/tokens.css` per `design (2).md` §2.5). Verifies every `useQuery` / `queryOptions` call uses the centralized `tenantQueryKey(tenantId, ...)` factory. | "Use semantic BuyOps Warm Minimal tokens instead of raw colors and scope React Query cache by tenant." |
| **API & Event Contracts (`contracts/`)** | `redocly lint` + `oasdiff` + `make generate && git diff --exit-code contracts/generated/` | OpenAPI 3.1 (`core.yaml`, `internal.yaml`, `ai.yaml`) and JSON Schemas (`document-ir`, `match-result`, `events`, `tools`) lint cleanly; generated TypeScript, Go, and Python types have zero manual drift. | "Keep frontend, Go, and Python payload types synchronized." |
| **Cross-Language Gate Parity** | `make test-contract-parity` (Go `go test ./internal/platform/identity/...` + Python `pytest tests/contract/test_identity_parity.py`) | Both Go gate verifier and Python gate evaluator execute every test case in `contracts/identity-rules/shared-test-vectors.jsonl` (strength units, denominators, multi-component salts, forms, routes, release markers, packs, hard negatives, `UNKNOWN`/`CONFLICT`). Exact verdict + reason-code parity required (`0` mismatches). | "Make sure Go and Python identity gate rules behave identically." |
| **PostgreSQL DDL & RLS (`db/migrations/`)** | `tools/architecture-lint/rls_ddl_lint.py` + `goose` up/down test against real PostgreSQL | Every non-global table MUST declare `tenant_id UUID NOT NULL`, `UNIQUE (tenant_id, id)`, composite tenant foreign keys `(tenant_id, ref_id)`, `ENABLE ROW LEVEL SECURITY`, `FORCE ROW LEVEL SECURITY`, fail-closed policy (`tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid`), positive quantity `CHECK`s, non-negative stock/money `CHECK`s, and append-only protection on `audit_events` and `stock_movements`. | "Remember to add tenant_id, composite FKs, RLS policies, and positive quantity checks to every migration." |
| **Security & Supply Chain** | `gitleaks detect` + `osv-scanner` + `trivy` + `scripts/verify_model_manifest.py` | Zero committed secrets in working tree or git history; zero unwaived Critical/High CVEs across `go.sum`, `uv.lock`, `pnpm-lock.yaml`, and Docker images; verified SHA256 digests and license allowlist in `services/ai/model-manifest.json`; CycloneDX SBOM emitted on CI release builds. | "Do not commit API keys, pin all dependencies, and verify model licenses." |

### 3.2 Structural Mistake-Locking Protocol (`/correct`)

Whenever a review or bug investigation surfaces a repeat mistake class twice during `WP01`..`WP12`, the team MUST lock it out at the highest feasible layer in this exact priority order (`target`):
1. **Architecture / Type System (Layer 01):** Make the invalid state unrepresentable (new branded type, unexported constructor, or schema constraint).
2. **Static Linter / AST / DDL Check (Layer 02):** Add a deterministic rule in `tools/architecture-lint/` or `golangci-lint`/`ruff`/`eslint`.
3. **Behavioral / Property Test (Layer 03):** Add a failing regression case to `contracts/identity-rules/shared-test-vectors.jsonl`, Hypothesis/Go fuzzing, or `verify-pharmamatch`.
4. **Prose (Layer 04 - last resort only):** Add a single bullet to `AGENTS.md` only if judgment cannot be expressed mechanically, and delete an obsolete bullet to keep `AGENTS.md` under 150 lines.

---

## 4. Layer 03: Runtime, Formal & AI Eval Verification (Summary Pointer)

Compilation and mocked unit tests are not completion evidence (`Prove It Works`). Layer 03 enforces three independent real-surface verification pillars, detailed completely in companion specifications:

1. **Runtime Feature Map Verification (`verify-pharmamatch`)**:
   - Located in `.agents/skills/verify-pharmamatch/` (`SKILL.md`, 8 feature cards under `features/*.md`, and executable harness `scripts/{launch,seed,verify,cleanup}.ts`).
   - Drives real local Compose services (`web`, `core-api`, `core-dispatcher`, `ai-api`, workers, PostgreSQL, Qdrant, Redis Broker/Cache, MinIO, Keycloak) using `pnpm verify <feature>` across all 8 core user journeys (`auth-and-tenant-isolation`, `catalog-and-indexing`, `document-ingestion-ocr`, `entity-resolution-review`, `procurement-sourcing-approvals`, `receiving-lots-inventory`, `three-way-invoice-reconcile`, `procurement-copilot-and-ai-ops`).
   - Produces auditable evidence bundles at `artifacts/verify/<feature>/{before.png,after.png,api-response.json,db-invariants.json,test-results.json}` plus Playwright/axe-core WCAG 2.2 AA snapshots across all 22 screen groups (41 routes).
   - Full specification, screen composition, token verification, and 8 Feature Map cards: see [04-ui-ux-design-and-feature-map.md](./04-ui-ux-design-and-feature-map.md).
2. **Formal Verification & Property-Based Testing (`formal/tla/`)**:
   - TLA+ safety and liveness model checks plus `stateDiagram-v2` specifications targeting the three concurrency-critical protocols:
     - **Durable Outbox + Job Ledger + Monotonic Lease Fencing** (`formal/tla/JobOutboxLeaseFencing.tla`, `AT-31`, `AT-32`, `ADR-0003`)
     - **PO Snapshot Approval + Source Allocation + Atomic Goods Receipt Stock Ledger** (`formal/tla/ProcurementStockLedger.tla`, `INV-05`..`INV-08`, `AT-17`..`AT-24`, `ADR-0012`)
     - **Copilot Action Proposal Confirmation State Machine** (`formal/tla/CopilotActionProposal.tla`, `INV-03`, `INV-11`, `INV-13`, `AT-29`, `AT-30`, `ADR-0008`)
   - Property-based testing (`Hypothesis` in Python + Go `testing/quick` / fuzzing) over strength/unit normalization, integer VND tax/remainder math, and cross-language `shared-test-vectors.jsonl` parity.
   - Full TLA+ invariants, fault-injection protocols, and Two-Tier Closed Verification Loop: see [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md).
3. **M09 Golden Dataset & Statistical Release Gates (`evaluation/`)**:
   - Group-disjoint synthetic corpus (`5,000` SKUs, `10,000` offers, `12,000` matching rows with `>= 25%` hard negatives, `250` documents, `300` OCR pages, `200` Copilot scenarios, `50` workflow integration scenarios) split `50% train / 15% calibration / 15% validation / 20% frozen test` by product family and layout template (`target`).
   - Fail-closed release gate: `CALIBRATED_AUTO_ENABLED=false` remains locked until held-out `Auto-match precision >= 99.5%` (one-sided 95% Clopper-Pearson lower bound, requiring ~600 zero-error independent decisions), `Critical unsafe acceptance = 0`, `Evidence coverage = 100%`, and `0` unauthorized Copilot writes are proven on an untouched frozen test manifest verified by SHA256.
   - Full 8-variant ablation matrix, statistical bounds, and anti-gaming rules: see [05-verification-and-recheck-loop.md](./05-verification-and-recheck-loop.md).

---

## 5. Layer 04: Token-Budgeted Prose & Repository `AGENTS.md` Template

### 5.1 Prose vs. Code/Tools Boundary Matrix (`target`)

| Content Type | Belongs in `AGENTS.md` (Layer 04)? | Authoritative Home |
|---|---|---|
| Repo orientation, service map, and exact `make` entrypoints | **Yes** (concise pointers) | `AGENTS.md`, `Makefile` |
| Non-negotiable product boundaries (synthetic-only, no clinical advice, no real payments/dispatch) | **Yes** (short rule list) | `AGENTS.md` + `spec (5).md` §1.4 & §2.4 |
| Formatting rules, import layering, no-float money, no-hex CSS, Pydantic `extra="forbid"` | **No** | Layer 02 (`golangci-lint`, `ruff`, `pyright`, `tools/architecture-lint/`) |
| Full API endpoint schemas, SQL tables, error payloads | **No** | `contracts/openapi/*.yaml`, `db/migrations/`, `contracts/schemas/` |
| Step-by-step UI test procedures and screenshot assertions | **No** | `.agents/skills/verify-pharmamatch/features/*.md` + `scripts/` |
| Detailed LLM system prompts for extraction and Copilot | **No** | `services/ai/prompts/<task>/vN.*` |
| Architectural rationale and rejected alternatives | **No** (index pointer only) | `docs/adr/0001-*.md` .. `0012-*.md` |

### 5.2 Concrete `<150-Line` `AGENTS.md` Template for `pharmamatch-ai` (`target`)

The template below is **42 lines** (`measured`), leaving 108 lines of headroom under the 150-line token budget for verified lessons that cannot be expressed in Layer 02 linters. Copy verbatim to the root of `pharmamatch-ai/` during `WP01`.

```markdown
# AGENTS.md - PharmaMatch AI (`pharmamatch-ai`)

Authoritative specs: `docs/spec (5).md` (logic, APIs, invariants, ADRs) and `docs/design (2).md` (visual system; supersedes `spec (5).md` §14.1 colors/typography). WP01 may optionally add canonical root `SPEC.md`/`DESIGN.md` links without modifying originals.

## 1. Repository Map & Ownership Boundaries
- `services/core/`: Go modular backend (`api`, `dispatcher`, `seed`). Single source of business truth, OIDC/RBAC authz, PostgreSQL `TenantTx` RLS persistence, VND integer arithmetic, hard-gate verifier, job ledger, outbox, and audit log.
- `services/ai/`: Python FastAPI + Celery workers (`scan`, `ocr`, `extract`, `match`, `index`, `general`) + bounded LangGraph. Owns OCR, parsing, retrieval, reranking, calibration proposals, and Copilot orchestration. **NEVER connects directly to business PostgreSQL tables.** All state commits go through fenced `/internal/v1/*` APIs on `services/core`.
- `apps/web/`: Next.js App Router BFF + UI (TypeScript strict, Tailwind, shadcn/ui, TanStack Query/Table). Warm Minimal BuyOps aesthetic via `styles/tokens.css` only. Never computes authoritative PO totals or enforces sole security checks.
- `contracts/`: OpenAPI 3.1 (`openapi/`), JSON Schemas (`schemas/`), Go/Python parity vectors (`identity-rules/shared-test-vectors.jsonl`), and machine-generated clients (`generated/` - never edit manually).
- `db/migrations/`: Single authoritative goose migration directory. Every tenant table requires `tenant_id`, `UNIQUE (tenant_id, id)`, composite FKs, and `FORCE ROW LEVEL SECURITY`.
- `.agents/skills/verify-pharmamatch/`: Repo-local Feature Map verification skill and CLI (`pnpm verify <feature>`).
- `tools/architecture-lint/`: Custom Layer 02 static guards (Go boundaries/no-float money, Python AST safety, Web hex-token ban, RLS DDL linter).
- `formal/tla/`: TLA+ specs (`JobOutboxLeaseFencing.tla`, `ProcurementStockLedger.tla`, `CopilotActionProposal.tla`).

## 2. Hard Invariants (Never Bypass)
1. **Identity Safety (`INV-01`, `INV-02`, `INV-14`)**: Never auto-accept or click-override a `CONFLICT` or `UNKNOWN` hard gate (`G01`..`G11`). Matching means identical commercial SKU, never clinical equivalence or substitution.
2. **Untrusted AI (`INV-03`, `INV-11`, `INV-13`)**: LLM output is untrusted proposal. Go validates every authoritative write, calculates integer VND money (`INV-06`), and requires explicit human confirmation for PO drafts, approvals, receipts, stock changes, and invoice acceptance.
3. **Tenant & Replay Safety (`INV-04`, `INV-07`, `INV-08`, `INV-09`, `INV-10`)**: Use `*db.TenantTx` for all tenant SQL, `If-Match` optimistic locking, `Idempotency-Key` on mutations, monotonic `FenceToken` on worker commits, and atomic ledger transactions. No negative available stock; no over-receipt; no double-billed invoice allocations.
4. **Honest Evidence & Scope (`INV-12`)**: Synthetic fixtures only (`SYN-PM-*`). No real supplier dispatch, no payments, no patient/PHI data, no clinical advice. Never fabricate metrics or enable `CALIBRATED_AUTO_ENABLED=true` without passing M09 held-out gates.

## 3. Core Commands (Run, Do Not Guess)
- `make bootstrap` - validate toolchain, verify `model-manifest.json`, generate contracts.
- `make up` / `make down` - start/stop full Compose stack (`web`, `core`, `ai`, workers, Postgres, Qdrant, Redis broker/cache, MinIO, Keycloak).
- `make migrate && make dataset && make seed` - apply migrations, generate synthetic corpus, seed dual isolated tenants.
- `make generate` - regenerate OpenAPI/JSON Schema clients (must produce clean diff in CI).
- `make lint` - run all Layer 02 guardrails (`golangci-lint`, `ruff`, `pyright`, `tsc`, `eslint`, `tools/architecture-lint/*`, `sqlc`, `gitleaks`, `osv-scanner`).
- `make test` - unit tests + Go/Python `shared-test-vectors.jsonl` parity + property tests.
- `make test-integration` - real PostgreSQL RLS, Redis, Qdrant, and MinIO integration tests.
- `make test-security` / `make test-faults` - cross-tenant negative tests, prompt/file injection, worker kill, broker loss, stale fence.
- `make test-e2e` / `pnpm verify <feature>` / `pnpm --filter @pharmamatch/web test:a11y` - Playwright + axe-core WCAG 2.2 AA + `artifacts/verify/<feature>/` evidence capture.
- `make eval EVAL_SUITE=all SPLIT=test CONFIG=<cfg>` - M09 benchmark suite (never tune on frozen `test` split).

## 4. Engineering Discipline (`pstack`)
- **Data Shape First**: Lock schema/contract in `contracts/` and `db/migrations/` before writing handlers or UI.
- **Boundary Discipline**: Parse and validate at HTTP/RPC/file/LLM boundaries; trust typed domain primitives inside.
- **No Slop or Comment Sermons**: Remove dead code, redundant wrappers, narrating comments, and unjustified lint ignores before review.
- **Real Surface Proof**: `"It compiles"` or mocked unit tests are not Done. Capture real CLI/DB/UI output under `artifacts/`.
- **Attack the Premise**: After 2 failed fix attempts sharing one assumption, STOP editing code. Write the assumption down, test it directly, and escalate to Lead/Human if the contract or upstream module is flawed.
- **No Self-Approval**: Implementation agents never approve their own PRs or modify frozen golden test manifests (`datasets/manifests/frozen-test.sha256`).

## 5. Escalation Triggers (Pause for Human)
Always pause before: enabling `CALIBRATED_AUTO_ENABLED=true`, breaking `/api/v1` compatibility, executing destructive DB drops, deploying to staging/cloud (`infra/terraform/`), waiving a High/Critical security finding, or altering `INV-01`..`INV-14`.
```

---

## 6. Layer 05: Human Review, 5-Stage Adoption Ladder & SLP Topology

### 6.1 Five-Stage Agentic Engineering Adoption Ladder (`target`)

Teams do not jump straight to parallel autonomous swarms on an empty repo (`inferred`). PharmaMatch AI climbs Lauren Tan's 5-stage ladder in lockstep with `WP01`..`WP12`:

```mermaid
flowchart LR
    S1["Stage 1: Reliable Single Agent (WP01 Foundation, AGENTS.md, Lockfiles, make up)"]
    S2["Stage 2: Reliable Feedback Loop (WP02-WP03 Layer 02 Linters, Real DB/Broker Tests, verify-pharmamatch)"]
    S3["Stage 3: Parallel Agents (WP02||WP03 and WP04-WP10 Isolated Git Worktrees, Frozen Contracts)"]
    S4["Stage 4: SLP Orchestration (Supervisor-Lead-Peer Governance, Contract Briefs, Independent Verifier)"]
    S5["Stage 5: Software Factory (WP11-WP12 Closed-Loop CI, M09 Eval Gates, Autonomous Re-Check, Evidence PRs)"]

    S1 --> S2 --> S3 --> S4 --> S5
```

| Stage | PharmaMatch AI Milestone | Entry Prerequisite | Exit Proof (`target`) |
|---|---|---|---|
| **1. Reliable Single Agent** | `WP01` | Empty repo + `spec (5).md` + `design (2).md`. | One agent boots full Compose stack, passes dual-tenant RLS negative tests (`AT-01`), generates typed contracts, and lands `<150-line` `AGENTS.md`. |
| **2. Reliable Feedback Loop** | `WP02`, `WP03` | Stage 1 green CI skeleton. | Every Layer 02 linter (`tools/architecture-lint/*`), `sqlc`, `shared-test-vectors.jsonl`, fault-injection (`AT-31`, `AT-32`), and `pnpm verify <feature>` runs deterministically in one command without human hand-holding. |
| **3. Parallel Agents** | `WP02 \|\| WP03`, `WP04`..`WP10` | Frozen OpenAPI/JSON Schema contracts + non-overlapping `OWNED_FILES` per worktree. | Multiple Git worktrees execute Go Core, Python AI, and Next.js Web slices concurrently with zero merge-conflict churn on shared state. |
| **4. SLP Orchestration** | `WP04`..`WP10` Integration | Active Lead + Peer write grants + clean-context Verifier. | Every handoff carries verbatim CLI/DB/UI evidence; Peer challenges resolve vertical contract gaps via Lead; zero self-approved merges. |
| **5. Software Factory** | `WP11`, `WP12`, Post-Release | All 12 WPs integrated + M09 frozen test corpus + full observability stack. | PRs, bug fixes, and model/prompt updates run autonomously through static guards -> integration/fault tests -> `verify-pharmamatch` -> M09 eval gate -> clean-context adversarial review -> evidence bundle ready for final human sign-off. |

### 6.2 SLP Multi-Agent Topology & Model-Tier Strategy (`target`)

Following `paseo-slp-orchestration` and `poteto-mode`, orchestration defines **authority, write ownership, and information flow** rather than role-play personas. Every brief explicitly separates **`OUTCOME`** (human goal), **`VERIFIED_CONSTRAINTS`** (hard invariants `INV-01`..`INV-14`), and **`CANDIDATE_SOLUTION (challengeable)`** (proposed mechanism that Peers may replace with evidence).

```mermaid
flowchart TB
    H["Human Operator (Product Goals, Irreversible Decisions, Release Sign-off)"]
    SUP["Supervisor (State & Outcome Governance, Zero Code Edits, Better-SLP Telemetry)"]
    LEAD["Lead Architect (Contract Lock, Vertical Dependency Triage, Integration Merge)"]
    P1["Implementation Peer A (Worktree: services/core + db/migrations)"]
    P2["Implementation Peer B (Worktree: services/ai + prompts/)"]
    P3["Implementation Peer C (Worktree: apps/web + styles/)"]
    VER["Independent Verification Agent (Clean Context, Distinct Model Family, interrogate + verify-pharmamatch)"]
    EV["Evidence Bundle (artifacts/*, CI Logs, M09 Eval Report, Audit Verdict)"]

    H <--> SUP
    SUP -->|"OUTCOME + VERIFIED_CONSTRAINTS"| LEAD
    LEAD -->|"Contract + OWNED_FILES Grant"| P1
    LEAD -->|"Contract + OWNED_FILES Grant"| P2
    LEAD -->|"Contract + OWNED_FILES Grant"| P3
    P1 -->|"Evidence-Bearing Handoff"| VER
    P2 -->|"Evidence-Bearing Handoff"| VER
    P3 -->|"Evidence-Bearing Handoff"| VER
    VER -->|"Verified Pass / Run-Proven Findings"| LEAD
    VER --> EV
    LEAD -->|"Integrated PR + Evidence Bundle"| H
```

#### Role Authority & Model-Tier Matrix (`target`)

| Role | Recommended Model Tier | Write Grant | Core Responsibilities & Guardrails |
|---|---|---|---|
| **Human Operator** | Human | Repository release & policy authority | Owns **The What**: approves irreversible actions (`CALIBRATED_AUTO_ENABLED=true`, cloud Terraform apply, API breaking changes, security waivers) and reviews evidence-backed PRs. |
| **Supervisor** | High-reasoning governance tier (e.g., Gemini 4 Argon High / equivalent) | Session scratchpad only (`0` repo code edits) | Clarifies `OUTCOME`, `VERIFIED_CONSTRAINTS`, `OPEN_ASSUMPTIONS`; enforces machine quiet windows for `make load`/`make eval` benchmarks; tracks Better-SLP simplification telemetry (subtracts unnecessary steps). |
| **Lead** | Frontier architectural/contract tier (e.g., Claude Opus 5.5 Medium/xHigh) | `contracts/**`, integration merges, `docs/adr/**` | Locks data shapes, OpenAPI/JSON Schema contracts, and `INV-01`..`INV-14` invariants before fan-out. Never pre-solves Peer implementation or edits inside an active Peer's `OWNED_FILES`. Triages Peer challenges into Decision-Changing Evidence vs. Low-Value Debate. |
| **Implementation Peers** | High-throughput coding tier (e.g., Gemini 3.8 Flash High or Claude Opus 5.5 High-Fast) | Exclusive `OWNED_FILES` in isolated Git worktree + **repo-wide read access** | Implement domain logic, migrations, tests, and UI strictly inside their worktree grant; run Layer 02 linters and local `verify-pharmamatch` before handoff. Forbidden from editing `datasets/manifests/` or weakening gates. |
| **Independent Verification Agent** | Distinct vendor/model family from the Implementation Peer (clean context, fresh session) | Read-only repo access + write to `artifacts/` audit output | Runs `interrogate` adversarial review: executes real Layer 02/03 commands, inspects `artifacts/verify/<feature>/` screenshots and SQL invariants, verifies tests check behavior rather than mocks, and rejects any unverified claim. Findings survive ONLY when proven by a real run. |

---

## 7. Complete Traceability Matrices

### 7.1 Architecture Decision Record Traceability (`ADR-0001`..`ADR-0012`)

| ADR | Architectural Decision (`spec.md` §23.2) | Poteto Layer(s) Enforcing | Concrete Enforcement Mechanism (`target`) | Owning WPs |
|---|---|---|---|---|
| **ADR-0001** | Go modular core + Python AI/workers, no microservice-per-module; clear write ownership. | Layer 01, Layer 02 | Monorepo package boundaries + `go_boundaries.go` + `py_ast_guard.py` banning direct business DB writes from `services/ai`. | `WP01`, `WP03` |
| **ADR-0002** | Pinned dependency/runtime/image/model version matrix and license checks (no `latest`). | Layer 01, Layer 02 | Committed `go.sum`, `uv.lock`, `pnpm-lock.yaml`, `services/ai/model-manifest.json` SHA256/license validator, `osv-scanner`, `trivy`. | `WP01`, `WP04`, `WP05`, `WP12` |
| **ADR-0003** | PostgreSQL job ledger + transactional outbox + Redis/Celery at-least-once bridge + monotonic lease fencing. | Layer 01, Layer 03 | Branded `FenceToken` + `FOR UPDATE SKIP LOCKED` relay + `formal/tla/JobOutboxLeaseFencing.tla` + fault tests (`AT-31`, `AT-32`). | `WP03`, `WP11`, `WP12` |
| **ADR-0004** | Exact commercial SKU identity rules (`G01`..`G11`) and synthetic-only boundaries; zero clinical equivalence or substitution. | Layer 01, Layer 02, Layer 03 | `IdentityGateVerdict` + `AllGatesPassedProof` + `contracts/identity-rules/shared-test-vectors.jsonl` Go/Python parity + hard-negative suite (`AT-07`..`AT-10`). | `WP02`, `WP05`, `WP06`, `WP11` |
| **ADR-0005** | Qdrant hybrid candidate generation, versioned BM25 sparse encoder, application-side RRF (`k=60`), local cross-encoder reranker, and generation rebuild/alias promotion. | Layer 01, Layer 03 | `catalog_index_generations` watermark + atomic alias verification + SQL rehydration + 8-variant ablation evaluation (`AT-11`, `AT-34`, `AT-38`). | `WP05`, `WP11` |
| **ADR-0006** | File routing (`openpyxl`/CSV deterministic -> Docling native PDF -> PaddleOCR scanned/photo fallback -> bounded multimodal fallback) and isolated worker images. | Layer 01, Layer 02, Layer 03 | Separate `worker-scan`, `worker-ocr`, `worker-extract` images; `py_ast_guard.py` enforces `openpyxl` safe mode; OCR CER & evidence coverage gates (`AT-04`, `AT-05`, `AT-06`). | `WP03`, `WP04`, `WP11` |
| **ADR-0007** | Calibration/abstention thresholds (`p_auto >= 0.995`, `margin >= 0.10`), Clopper-Pearson 95% LCB statistical evidence, and fail-closed `CALIBRATED_AUTO_ENABLED=false` rollout. | Layer 03, Layer 05 | Frozen held-out eval gate + CI block on unsafe auto-match + Human sign-off gate before enabling calibrated automation (`AT-10`, `AT-38`). | `WP05`, `WP11` |
| **ADR-0008** | Single bounded LangGraph workflow, strict JSON Schema typed read tools, and expiring `ActionProposal` confirmation vs. autonomous multi-agent swarms. | Layer 01, Layer 02, Layer 03 | Pydantic `extra="forbid"` tool schemas, server-injected actor context, `formal/tla/CopilotActionProposal.tla`, adversarial injection/replay suite (`AT-28`..`AT-30`). | `WP09`, `WP11` |
| **ADR-0009** | OIDC PKCE + Go RBAC + PostgreSQL `FORCE ROW LEVEL SECURITY` + composite `(tenant_id, id)` FKs + tenant-scoped Qdrant/MinIO/Redis + audited support grants. | Layer 01, Layer 02, Layer 03 | `*db.TenantTx` wrapper, `rls_ddl_lint.py`, `web_token_guard.mjs` tenant query keys, dual-tenant negative security tests (`AT-01`, `AT-36`, `AT-40`). | `WP01`, `WP10`, `WP11` |
| **ADR-0010** | GKE default cloud topology for perpetual dispatcher/Celery workers, cost-limited single-node demo profile, Terraform teardown, and verified backup/restore drill. | Layer 02, Layer 03, Layer 05 | `infra/terraform/`, `infra/k8s/`, `trivy` IaC scan, `scripts/backup` & `scripts/restore` drill (`AT-37`), Human deploy approval. | `WP12` |
| **ADR-0011** | Pluggable `ModelGateway` provider routing, redacted prompts/logs/traces, atomic DB token budget reservation, and versioned prompt templates (`services/ai/prompts/`). | Layer 01, Layer 02, Layer 03 | `ai_usage_events` ledger, circuit breaker + retry/fallback tests (`AT-33`), log redaction negative assertions, Langfuse + OTel span links. | `WP04`, `WP09`, `WP11`, `WP12` |
| **ADR-0012** | Integer VND `VndAmount` math, half-up line tax rounding, largest-remainder proportional invoice allocation, and simulation-only supplier dispatch/invoice boundaries. | Layer 01, Layer 02, Layer 03 | `go_boundaries.go` float-money ban, `formal/tla/ProcurementStockLedger.tla`, `SimulationSupplierAdapter` watermark, E2E procurement/receipt/invoice tests (`AT-16`..`AT-27`). | `WP07`, `WP08`, `WP10` |

### 7.2 Product Module Traceability (`M01`..`M10`, `X01`)

| Module | Spec Sections | Primary Code Packages | Layer 01-03 Enforcement Summary | Invariants | Primary Acceptance Tests |
|---|---|---|---|---|---|
| **M01: Pharmaceutical Product Catalog** | §§5, 6, 8.7 | `services/core/internal/catalog`, `services/ai/pharmamatch/indexing`, `apps/web/app/(workspace)/catalog` | Immutable `sku_revisions`, deterministic identity signatures, verified alias governance, atomic index generations. | `INV-01`, `INV-02`, `INV-10` | `AT-02`, `AT-03`, `AT-11`, `AT-34` |
| **M02: AI Document Processing** | §§7.1-7.3 | `services/core/internal/document`, `services/ai/pharmamatch/{parsers,ocr}`, `worker-scan`, `worker-ocr` | Quarantined MinIO blobs, magic MIME/AV/bomb rejection, non-root parser sandbox, page-routed Docling/PaddleOCR. | `INV-04`, `INV-11` | `AT-04`, `AT-05`, `AT-06`, `AT-31` |
| **M03: Intelligent Data Extraction** | §§7.4-7.6, 15 | `services/ai/pharmamatch/{extraction,providers}`, `contracts/schemas/document-ir` | Pydantic `extra="forbid"` `DocumentIR`, mandatory `EvidenceRef` validation, bounded 1-repair/1-fallback cap, CSV formula escaping. | `INV-02`, `INV-03`, `INV-11`, `INV-12` | `AT-04`, `AT-05`, `AT-13`, `AT-33`, `AT-35` |
| **M04: Intelligent Product Matching** | §§8, 16 | `services/core/internal/{matching,platform/identity}`, `services/ai/pharmamatch/{normalization,retrieval,rerank,matching,calibration}` | Exact SQL fast path, BM25+BGE-M3+RapidFuzz, RRF (`k=60`), cross-encoder, Go/Python `G01`..`G11` parity, fail-closed calibration. | `INV-01`, `INV-02`, `INV-12`, `INV-14` | `AT-07`..`AT-11`, `AT-13`, `AT-34`, `AT-38` |
| **M05: Human-in-the-Loop Review** | §§9, 14 | `services/core/internal/review`, `apps/web/app/(workspace)/review` | Advisory leases + `If-Match` CAS, evidence-backed corrections creating new `row_revisions`, explicit exclusions, no gate-override button. | `INV-01`, `INV-02`, `INV-10`, `INV-14` | `AT-12`..`AT-15`, `AT-36` |
| **M06: AI Procurement Copilot** | §§10, 15 | `services/core/internal/copilot`, `services/ai/pharmamatch/{graphs,tools}`, `apps/web/app/(workspace)/copilot` | Bounded LangGraph (`<=3` LLM steps, `<=6` tools, `45s` cap), actor-delegated Go read tools, expiring `ActionProposal` CAS confirmation, SSE streaming. | `INV-03`, `INV-04`, `INV-11`, `INV-12`, `INV-13` | `AT-28`..`AT-30`, `AT-33`, `AT-36`, `AT-39` |
| **M07: Procurement Workflow** | §§4, 6.3-6.5, 11 | `services/core/internal/{supplier,purchase,receiving,inventory,invoice}`, `apps/web/app/(workspace)/{suppliers,offers,purchase-requests,purchase-orders,approvals,receipts,inventory,invoices}` | `VndAmount` integer math, immutable PO snapshots, independent approvals, `SimulationSupplierAdapter`, atomic stock ledger, 3-way invoice reconciliation. | `INV-04`..`INV-10`, `INV-13` | `AT-15`..`AT-27` |
| **M08: Asynchronous Processing** | §12 | `services/core/internal/{jobs,outbox}`, `services/core/cmd/dispatcher`, `services/ai/pharmamatch/workers` | SQL durable job ledger, `FOR UPDATE SKIP LOCKED` outbox relay, monotonic `FenceToken`, 20s/90s lease heartbeat, 30s reconciler redrive. | `INV-04`, `INV-10` | `AT-20`, `AT-31`..`AT-34`, `AT-39` |
| **M09: AI Evaluation** | §16 | `datasets/generator/`, `evaluation/`, `services/ai/pharmamatch/eval` | Group-disjoint golden corpus, frozen SHA256 test manifest, 8-variant ablation, Clopper-Pearson 95% LCB statistical gate, error taxonomy artifacts. | `INV-01`, `INV-12` | `AT-38` |
| **M10: AI Observability & Operations** | §§15.5, 18 | `services/core/internal/observability`, `services/ai/pharmamatch/observability`, `infra/observability/`, `docs/runbooks/` | W3C `traceparent` + async span links, Langfuse + OTel + Prometheus/Grafana dashboards, `ai_usage_events` cost ledger, alerts, 7 runbooks. | `INV-10`, `INV-12` | `AT-33`, `AT-37`, `AT-38` |
| **X01: Platform Capabilities** | §§2, 3, 5, 13, 14, 17, 19, 20 | `services/core/internal/{auth,tenant,audit,reporting,config}`, `apps/web/lib/`, `contracts/`, `db/migrations/`, `infra/`, `tools/architecture-lint/` | OIDC PKCE, RBAC + SoD, `*db.TenantTx` `FORCE RLS`, idempotency middleware, OpenAPI 3.1 + generated clients, CI/CD, Terraform/GKE, backup/restore, WCAG 2.2 AA & VI/EN i18n. | `INV-04`, `INV-10`, `INV-11` | `AT-01`, `AT-35`..`AT-37`, `AT-39`, `AT-40` |
