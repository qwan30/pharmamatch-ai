# DESIGN.md — PharmaMatch AI

**Version:** 1.0 · **Status:** implementation baseline  
**Product:** PharmaMatch AI — Intelligent Pharmaceutical Procurement & Product Matching  
**Design direction:** BuyOps-inspired Warm Minimal Enterprise SaaS  
**Primary reference:** user-selected BuyOps Approvals screenshot (2048 × 1536 WebP)  
**Companion:** `spec.md`, particularly §14 (Frontend and UX), functional requirements, permissions, state machines and acceptance criteria.

> This is the canonical visual and interaction design contract for PharmaMatch AI. Apply it to the entire full-release product, not just the Approvals page. The reference is a visual inspiration, not a source-code template or permission to reuse its logo, assets or proprietary design files.

**Precedence:** This document supersedes the earlier *visual* palette, typography, component styling and layout defaults in `spec.md` §14.2 wherever they conflict (in particular the previous teal primary). `spec.md` remains authoritative for business logic, API contracts, security, routes, permissions and state transitions. Do not remove any required workflow to fit a reference image. Use Next.js + TypeScript + Tailwind + shadcn/ui as already specified; a starter is scaffolding, never the visual authority. No additional design library is required.

**Language:** English implementation specification; all visible strings must be localizable to English and Vietnamese.  
**Terminology:** MUST / MUST NOT = required; SHOULD = preferred unless a documented exception is necessary; MAY = optional.  
**Source distinction:** Pixel observations are approximate samples from a compressed screenshot. All font selections, logical pixel dimensions, accessibility adaptations, semantic mappings and route-specific compositions below are deliberate implementation decisions, not claims about BuyOps' original design system.

## 01 — Overview

### 1.1 Design philosophy & brand identity

PharmaMatch AI is a professional workspace for pharmacists, procurement operators, reviewers, warehouse staff, finance approvers and AI operators. It should look and behave like a mature B2B SaaS application rather than a consumer pharmacy, generic admin theme or AI chatbot demo.

| Principle | Implementation consequence |
| --- | --- |
| Calm, warm and minimal | Warm ivory navigation; predominantly white working area; muted olive brand color; quiet neutral surfaces. |
| Operational clarity | The page title, actionable queue, status, entity identity, amount and next action are immediately recognizable. |
| Dense but breathable | Compact tables and controls; generous separation between sections, not oversized cards or empty decorative space. |
| Data before decoration | Charts, metrics and timelines explain a decision. Every chart has an actual data source, denominator and accessible alternative. |
| Human-controlled AI | Evidence, exact SKU identity, uncertainty and correction affordances come before automation claims. |
| Consistency across modules | Reuse tokens, shell, controls, states and patterns; no per-page design language. |
| Trust and traceability | Approval and match decisions show actor, reason, snapshot/version, time and audit history when authorized. |

**Brand character:** precise, grounded, confident, restrained, human-centered. Avoid a clinical-blue hospital aesthetic, neon AI gradients, oversaturated green, heavy black backgrounds and ecommerce promotional design.

**Logo:** a simple original PharmaMatch AI wordmark with a small abstract matching/connection mark. Use monochrome charcoal or olive, with a compact mark when the sidebar collapses. Do not reuse the BuyOps or Buymed logo, imply affiliation, or use medical symbols that imply official accreditation. A text wordmark is sufficient until an original vector asset is designed.

**Tone of copy:** direct and task-oriented: “Review match”, “Approve purchase request”, “Source unavailable”, “Strength mismatch”, “Request changes”. Avoid “AI magic”, unsupported accuracy promises and ambiguous “Continue” labels for consequential actions.

### 1.2 Reference analysis — what to preserve

The selected screenshot shows a desktop Approvals workspace inside a rounded presentation frame. Its core aesthetic is the contrast between a warm sidebar and an almost-white main canvas, not the external presentation border.

| Visual observation | Apply to PharmaMatch AI |
| --- | --- |
| Ivory left rail, approximately 19% of the displayed app width | Fixed desktop navigation around 248px; group by business function; account anchored at bottom. |
| White canvas with small top utility row | Global search with keyboard shortcut, notifications, settings/account, tenant and branch context. |
| Large “Approvals” heading, muted explanatory sentence | Standard compact page header with a clear task-oriented subtitle. |
| Pill-shaped tabs; dark olive selected state | Status filter chips for document, review, approval and PO queues. |
| Three summary panels with pale gray frames and white inset content | Compact summary band, variable-width center metric, optional decision-oriented visualization. |
| Donut, stacked allocation bar and radial progress gauge | Use sparingly for status proportions, pending value distribution and progress with explicit units and denominator. |
| Main workflow cards grouped into a scrollable queue | Approval inbox and match-review queue emphasize status and next action. |
| Horizontal stage progression with completed/current/upcoming markers | Purchase request/PO approval steps, document processing and receipt/reconciliation timelines. |
| Thin inset border around financial impact | An evidence/impact subsection displaying actual totals or policy checks. |
| Green filled Approve; red outlined Reject; neutral Request Changes | Preserve action hierarchy; improve contrast and confirm high-impact operations. |

**Do not reproduce the reference literally:** the external gray background, mockup margins, cropped bottom, screenshot sample people, company names, amounts and counts are not application UI requirements. Some displayed percentages and counts in the reference do not establish a consistent mathematical denominator; do not copy them. Do not add a budget module solely to reproduce the example card: only show budget impact if a verified budget capability exists in `spec.md` and the API.

### 1.3 Product-wide design signature

All screens MUST share the following recognizable patterns:

- Warm ivory navigation and white workspace; olive primary action and selected status pill.
- 1px quiet borders, nested surfaces where helpful, modest 8–12px radii, minimal shadows.
- Lucide outline icons, neutral text, tabular numbers, short status labels.
- Page header → optional summary band → toolbar → work area → contextual detail.
- Operational pages prioritize tables and work queues over large marketing-style tiles.
- AI features use limited lavender accents and explicit source/evidence affordances. Purple is not a proxy for correctness.
- At least one useful action or drill-down per KPI; no ornamental dashboards.

The default release design is light theme. Dark mode is optional only if enabled as a complete, tested product-wide preference; never expose a nonfunctional theme switch.

## 02 — Colors

### 2.1 Reference palette and accessibility adaptation

The source image was inspected at its native size. Large flat regions contain white `#FFFFFF`, warm ivory `#FAF8F4`, neutral panel gray `#F8F8F8` and external mockup gray `#F1F1F1`. The selected Pending chip contains approximately `#414F41`; the filled Approve button is approximately `#229914`. Chart accents include lavender, yellow, peach and muted olive.

The production design retains these visual relationships, but changes the bright Approve green to `#207A17` for white button text. The original sampled green gives only about 3.73:1 contrast against white; the adapted green gives about 5.44:1. All colors in the implementation tables below are deliberate tokens, not exact claims about the original design.

### 2.2 Core palette — light theme

| Token | Hex | Usage |
| --- | --- | --- |
| `background` | `#FFFFFF` | Main workspace |
| `foreground` | `#151715` | Primary text, titles, numeric values |
| `sidebar` | `#FAF8F4` | Warm ivory left navigation |
| `sidebar-foreground` | `#30342F` | Navigation text |
| `card` / `popover` | `#FFFFFF` | Primary work surfaces, menus |
| `muted` | `#F8F8F8` | Summary frame, row groups, stepper backgrounds |
| `muted-foreground` | `#626662` | Secondary descriptions, metadata |
| `subtle` | `#F1F1F1` | Neutral track, disabled background |
| `border` | `#E4E4E4` | Decorative borders and separators |
| `input` | `#8B9289` | Functional input boundary where no other clear outline exists |
| `primary` | `#414F41` | Main action, selected filter, brand |
| `primary-hover` | `#354235` | Hover |
| `primary-active` | `#2F3B30` | Pressed |
| `primary-foreground` | `#FFFFFF` | Text on olive fill |
| `secondary` | `#E8EEE6` | Subtle brand-tinted selection |
| `secondary-foreground` | `#414F41` | Text on brand tint |
| `accent` | `#F1F1F1` | Neutral hover/selection |
| `accent-foreground` | `#151715` | Text on neutral accent |
| `ring` | `#4D6550` | Keyboard focus outline |
| `overlay` | `rgba(21,23,21,0.40)` | Modal backdrop |

`#E4E4E4` is a decorative border, not a sufficient contrast boundary for every interactive control. Use the functional input token or a clearly distinguishable alternative for controls that require one. Never use pale gray text on white for meaningful data.

### 2.3 Semantic colors

| Semantic role | Foreground | Background | Use |
| --- | --- | --- | --- |
| Success / verified | `#216B20` | `#EAF5E8` | Approved, completed, exact match confirmed |
| Warning / pending | `#875500` | `#FFF3DB` | Needs review, pending approval, nearing expiry |
| Danger / mismatch | `#B42318` | `#FDECEA` | Rejected, blocked, critical mismatch |
| Info / processing | `#285B88` | `#EAF2FB` | Queued, processing, in transit |
| AI suggested | `#5942A6` | `#F0ECFF` | AI proposal, extracted fields, tool activity |
| Neutral / draft | `#565C56` | `#F1F1F1` | Draft, unknown, canceled, unavailable |
| Attention / priority | `#815033` | `#FAF1E9` | Long waiting time, elevated priority |

**Action colors:** `success-action #207A17` → hover `#286D22`; `destructive #B42318` → hover `#912018`; use white text on filled semantic buttons. Standard Reject is a red-text outline button on white; use filled red only inside a destructive confirmation when appropriate. Do not present every positive operation as a bright green button; olive is the general primary, green is explicit approval/confirmation.

**State mapping rules:**
- Business states and AI states remain distinct. “AI suggested” never means approved, matched or safe to order.
- Show canonical state labels from domain mappings, not a client guess from a number.
- Unmatched or missing identity fields are not green; hard-rule conflicts are red even when similarity is high.
- Low stock/near expiry = warning; expired/quarantined/blocked = clearly labeled danger or restricted state; stock availability must reflect real quantities.
- Unknown, unavailable and no-data are neutral; never fabricate a zero or mark them successful.
- Every meaningful state includes text; add icon/reason as appropriate. Color alone is insufficient.

### 2.4 Data visualization palette

| Token | Hex | Recommended use |
| --- | --- | --- |
| `chart-olive` | `#414F41` | Primary metric, selected series |
| `chart-lavender` | `#AC9AFD` | Comparison series, neutral allocation or AI series |
| `chart-yellow` | `#F5CA5D` | Pending segment |
| `chart-peach` | `#FBA685` | Exceptions/attention segment |
| `chart-mauve` | `#AC88AD` | Additional categorical series |
| `chart-cream` | `#EAE5D0` | Minor allocation segment |
| `chart-track` | `#F1F1F1` | Unfilled progress track |
| `chart-label` | `#565C56` | Axes, legends, accessible labels |

Do not use lavender for “Approved” in one chart and “Rejected” in another. For state charts use a stable mapping (verified olive/green, pending amber, rejected red/peach, neutral gray) with direct labels; lighter fills are decorative and may need stronger outlines, patterns or textual alternatives. For categorical allocations, use the remaining palette with legends. Do not put white small text on pastel chart segments. Avoid gradient charts unless needed for data encoding and documented.

### 2.5 CSS token implementation

Define colors once in `apps/web` global theme CSS (adapt the path to the monorepo convention in `spec.md`). Map Tailwind and shadcn/ui to the variables instead of maintaining two palettes. Use the installed Tailwind version's supported theme syntax; the following is a framework-independent variable contract.

```css
:root {
  color-scheme: light;
  --background: #ffffff;
  --foreground: #151715;
  --card: #ffffff;
  --card-foreground: #151715;
  --popover: #ffffff;
  --popover-foreground: #151715;
  --primary: #414f41;
  --primary-foreground: #ffffff;
  --primary-hover: #354235;
  --primary-active: #2f3b30;
  --secondary: #e8eee6;
  --secondary-foreground: #414f41;
  --muted: #f8f8f8;
  --muted-foreground: #626662;
  --subtle: #f1f1f1;
  --accent: #f1f1f1;
  --accent-foreground: #151715;
  --border: #e4e4e4;
  --input: #8b9289;
  --ring: #4d6550;
  --sidebar: #faf8f4;
  --sidebar-foreground: #30342f;
  --sidebar-primary: #414f41;
  --sidebar-primary-foreground: #ffffff;
  --sidebar-accent: #ffffff;
  --sidebar-accent-foreground: #151715;
  --sidebar-border: #e4e4e4;
  --sidebar-ring: #4d6550;
  --success: #216b20;
  --success-bg: #eaf5e8;
  --success-action: #207a17;
  --success-action-hover: #286d22;
  --warning: #875500;
  --warning-bg: #fff3db;
  --danger: #b42318;
  --danger-bg: #fdecea;
  --destructive: #b42318;
  --destructive-foreground: #ffffff;
  --destructive-hover: #912018;
  --info: #285b88;
  --info-bg: #eaf2fb;
  --ai: #5942a6;
  --ai-bg: #f0ecff;
  --neutral: #565c56;
  --neutral-bg: #f1f1f1;
  --attention: #815033;
  --attention-bg: #faf1e9;
  --chart-1: #414f41;
  --chart-2: #ac9afd;
  --chart-3: #f5ca5d;
  --chart-4: #fba685;
  --chart-5: #ac88ad;
  --chart-6: #eae5d0;
  --chart-track: #f1f1f1;
  --chart-label: #565c56;
  --overlay: rgba(21, 23, 21, 0.40);

  --radius: 0.5rem;
  --radius-control: 0.375rem;
  --radius-card: 0.625rem;
  --radius-panel: 0.75rem;
  --radius-pill: 9999px;
  --shadow-raised: 0 1px 2px rgb(21 23 21 / 5%);
  --shadow-popover: 0 4px 16px rgb(21 23 21 / 8%);
  --shadow-overlay: 0 8px 32px rgb(21 23 21 / 12%);
  --sidebar-width: 248px;
  --sidebar-collapsed-width: 64px;
  --header-height: 64px;
  --page-padding: 24px;
}
```

Use semantic classes such as `bg-background`, `text-muted-foreground`, `bg-primary`, `border-border` and component variants. Do not write arbitrary hex colors inside screen components. Export chart colors from the same semantic token source; do not ship a second hardcoded JavaScript palette. Ensure portal-based popovers and dialogs inherit the theme.

### 2.6 Contrast and accessibility

Target WCAG 2.2 AA as already required by `spec.md`: at least 4.5:1 for normal text, 3:1 for large text and relevant non-text UI boundaries/focus indicators, subject to standard exceptions. Spot checks of proposed pairs (sRGB relative luminance formula):

| Pair | Calculated contrast |
| --- | ---: |
| `#151715` on white | 18.02:1 |
| `#626662` on white | 5.84:1 |
| `#626662` on ivory | 5.51:1 |
| White on olive primary | 8.68:1 |
| White on adapted green action | 5.44:1 |
| `#216B20` on success background | 5.87:1 |
| `#875500` on warning background | 5.73:1 |
| `#B42318` on danger background | 5.75:1 |
| `#5942A6` on AI background | 6.59:1 |
| `#8B9289` against white | 3.20:1 |

These are token pair checks, not a completed accessibility audit. Verify actual rendered combinations including borders, focus, charts, hover, disabled, modal backdrop and responsive states. Avoid reducing text opacity for enabled controls. Decorative elements need not carry meaning.

## 03 — Typography

### 3.1 Font family

The screenshot resembles a neutral contemporary sans-serif, with compact text and restrained headings. The exact typeface and weights cannot be determined reliably from pixels alone.

**Selected font: Inter** (locally hosted with appropriate license, Vietnamese diacritics supported). It balances enterprise readability, numeric clarity and compact tables. Geist is an acceptable single-family alternative if already standardized and verified for Vietnamese. Do not mix display fonts.

```css
/* --font-inter is provided by the application's licensed font loader. */
:root {
  --font-sans: var(--font-inter, Arial), system-ui, -apple-system,
    BlinkMacSystemFont, "Segoe UI", sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Consolas, monospace;
}
body {
  font-family: var(--font-sans);
  font-size: 14px;
  line-height: 1.5;
  font-weight: 400;
  color: var(--foreground);
}
.numeric {
  font-variant-numeric: tabular-nums lining-nums;
}
```

Use only necessary font files/weights (typically 400, 500, 600, 700 or a variable font). Do not embed a downloaded font with uncertain rights. `font-display: swap` or equivalent is preferred; verify font loading and fallback layout.

### 3.2 Scale and hierarchy

| Role | Size / line height | Weight | Example |
| --- | --- | --- | --- |
| Page title / H1 | 28 / 36px | 600 | Approvals, Product catalog |
| Page title on narrow screen | 24 / 32px | 600 | Documents |
| Section / H2 | 20 / 28px | 600 | Matching summary |
| Detail/card title / H3 | 16 / 24px | 600 | Purchase request PR-1042 |
| Compact panel heading | 14 / 20px | 500–600 | Pending value |
| Main KPI | 28 / 36px | 600 | 25,900,000 ₫ |
| Compact monetary total | 22 / 30px | 600 | 12,500,000 ₫ |
| Body and form | 14 / 21px | 400 | Description, input text |
| Table body | 13–14 / 20px | 400 | SKU, supplier, quantities |
| Button/nav | 14 / 20px | 500 | Approve |
| Metadata / helper | 12–13 / 18px | 400 | Waiting 2 days |
| Small label | 12 / 16px | 500 | FINANCE |
| Code / ID when needed | 12 / 18px | 400 | Trace or SKU identifier |

Use normal sentence case for most headings, navigation and controls. Uppercase is reserved for quiet sidebar group labels or short identifiers. Titles use subtle negative tracking only when needed (e.g. -0.02em); do not tightly track Vietnamese body text. Avoid extra-bold and excessively large hero text.

### 3.3 Data typography and localization

- Right-align numeric columns and money; align headings with their data. Use tabular numerals for prices, totals, durations, percentages and quantities.
- Format VND and quantities using locale-aware formatting and exact backend precision. Preserve currency code for mixed-currency data. No floating-point client-side business calculations.
- Use backend timestamps and an explicit display timezone; expiry dates are calendar dates, not shifted timestamps.
- Allow supplier/product names and Vietnamese diacritics to wrap. Truncate only secondary summaries and provide an accessible full-text affordance. Never truncate a decision-critical strength, dosage form, pack size or mismatch reason.
- Label forms and tables with semantic HTML; use one H1 per page and logical heading levels. Icons supplement rather than replace accessible names.
- Keep prose in reasonable widths (around 70–80 characters where possible); full-width tables are appropriate for operational data.

## 04 — Layout

### 4.1 Spacing and grid

Base unit: **4px**. Default section rhythm: 8/12/16/24px.

| Token | Size | Use |
| --- | ---: | --- |
| `space-1` | 4px | Icon-label micro spacing, compact badge |
| `space-2` | 8px | Control gap, small internal spacing |
| `space-3` | 12px | Panel/card inset, related field gap |
| `space-4` | 16px | Standard card padding, form rows |
| `space-5` | 20px | Group separation |
| `space-6` | 24px | Desktop page padding, major section gap |
| `space-8` | 32px | Larger page group gap |
| `space-10` | 40px | Sparse settings/form section gap |
| `space-12` | 48px | Rare major separation |

Use a 12-column responsive content grid and 16px gutters for general layout. The approval summary strip is an intentional exception: 3 columns roughly `1fr 1.28fr 1fr`, 8–12px gaps to mimic the reference's compact grouping. Standard data pages use `minmax(0, 1fr)` to avoid overflowing the shell. Main content may grow to the full available width; only prose forms have a narrower max-width (typically 768–960px).

### 4.2 Desktop application shell

Reference view: target 1440×900 logical pixels (also test 1280×800 and 1920×1080). The screenshot's external mockup spacing is not part of the live app.

```text
+----------------------+----------------------------------------------------------+
| PharmaMatch AI       | Search [Ctrl/⌘ K]       Branch / Tenant   Bell   Account |
|                      +----------------------------------------------------------+
| WORKSPACE            | Approvals                                  [Oldest first]|
| Overview             | Review purchase requests awaiting your decision.         |
| Documents            | [Pending (n)] [Approved] [Rejected] [All]                |
| Review queue         | +--------------+------------------+--------------------+ |
|                      | | Status       | Pending value    | Queue progress     | |
| PROCUREMENT          | | donut/legend | exact total/bar  | gauge + counts     | |
| Purchase requests    | +--------------+------------------+--------------------+ |
| Approvals            | [Search ...] [Sort] [Filters]          [Select eligible] |
| Purchase orders      | +------------------------------------------------------+ |
| Receipts             | | PR identity   Priority                 Exact amount | |
|                      | | Owner, time, note                           Waiting | |
| CATALOG & SUPPLIERS  | | [Completed] ------ [Current] ------ [Upcoming]       | |
| Products / SKUs      | | Impact / policy / evidence summary                   | |
| Suppliers / Offers   | | [Approve] [Reject] [Request changes] [Open details]   | |
|                      | +------------------------------------------------------+ |
| INVENTORY & FINANCE  | | Next item ...                                        | |
| Inventory / Invoices | +------------------------------------------------------+ |
| Reports              |                                                          |
|                      |                                                          |
| AI WORKSPACE         |                                                          |
| Copilot / Knowledge  |                                                          |
| AI Operations        |                                                          |
|                      |                                                          |
| Settings             |                                                          |
| [Avatar] User / Role |                                                          |
+----------------------+----------------------------------------------------------+
```

- Sidebar: 248px expanded, 64px icon-only collapsed; `#FAF8F4`, right separator, 12px inner padding. Sticky at desktop with independently scrollable navigation and anchored account/footer. Logo area height ~64px. Group headings separated by 16–24px. Row height 38–40px, horizontal padding 12px, 16–18px outline icon, 8–10px gap. Active row = white with subtle border and medium text; optional thin olive marker only if needed. Hover = muted neutral. Counts derive from authorized API data.
- Navigation groups above are illustrative grouping of existing routes, not new routes or permission grants. Conditionally expose Catalog, Finance, AI Operations, Reports, Audit, administration and settings based on actual roles. Use expandable groups for many routes; no overwhelming flat list.
- Top utility header: 64px high, white, quiet bottom divider only if sticky. Search field about 240–280px on wide screens with shortcut hint; tenant/branch switcher, alerts and account aligned right. Display current context prominently whenever data scope matters.
- Main content: 24px desktop horizontal and top padding; heading → 4px subtitle gap → 16px filters or next section. Route breadcrumbs are helpful on detail pages, not repeated needlessly on every top-level route.
- Prefer the main content as the primary scroll container; avoid nested scroll except table, sidebar, document preview and independent review panes. Sticky elements must not cover focused controls.
- Detail page uses top identity/header, optional tabs and a right contextual summary rail. Full-screen workspace for complex review. Drawer for quick inspection or simple edits; modal only for focused decisions.

### 4.3 Breakpoints and responsive behavior

| Width | Shell and content | Work area behavior |
| --- | --- | --- |
| ≥ 1440px | Expanded sidebar; 24–32px page padding | 3-panel summary; review panes visible concurrently |
| 1025–1439px | Expanded or user-collapsed sidebar; 24px padding | Compact 3 panels where they fit; 2-pane review + candidate drawer if constrained |
| 769–1024px | Default collapsed sidebar; 16px padding | 2 summary columns; tables scroll; source/data panes via split or tabs |
| ≤ 768px | Off-canvas accessible nav drawer; 12–16px padding | Single-column summaries, tabbed document review, full-width actions or sticky action bar |
| ≤ 375px | Minimal header with search/branch accessible through controls | No page-level horizontal overflow; table scroll limited to its own container |

Use available content width, not viewport alone, to decide panel layouts (container queries or equivalent). Use `min-width: 0` and explicit overflow handling. On desktop, primary data tables show row height ~44–48px; on touch devices important targets should be at least 44×44px. For dense desktop inline controls, maintain at least 24px target or compliant spacing. Preserve horizontal scroll for genuinely wide tables; keep key identity and actions visible or accessible. Never hide critical financial or pharmaceutical identity data on mobile; use an expanded row/details view.

### 4.4 Route-level screen composition

These compositions extend the approved routes in `spec.md` §14.3. Do not invent backend capabilities, fake metrics or new role permissions.

| Area / route | Layout signature |
| --- | --- |
| `/login`, `/invite`, `/app/select-tenant` | Minimal centered auth/context panel, original wordmark, ivory backdrop, actual OIDC actions. |
| `/app/overview` | Page header, compact KPI strip, work queue, spend/expiry/alerts backed by actual APIs. |
| `/app/catalog/products`, `/app/catalog/skus` | Full-width catalog data table, search/facets, identity fields, active filters, product detail tabs and source evidence. |
| `/app/catalog/imports` | Import history and multi-step upload/dry-run/review/publish detail; show row errors and index status. |
| `/app/suppliers`, `/app/offers` | Table + supplier profile, offer comparison matrix with exact SKU, package, price, validity, MOQ and source. |
| `/app/documents` | Document inbox, upload action, processing status, stage filters, retry/cancel when authorized. |
| `/app/documents/[id]` | Document identity/status, overview, extracted rows, match candidates, source viewer and history. |
| `/app/review`, `/app/review/[id]` | Work queue, issue severity, claim state; evidence-centered split/triple pane; decision bar. |
| `/app/purchase-requests` | Request list and detail editor with exact SKU rows, amounts, actor, status timeline. |
| `/app/purchase-requests/[id]/sourcing` | Line-by-line comparison, allocation table and sticky validated total; explicit stale offer/shortage warnings. |
| `/app/approvals` | BuyOps-inspired summary band, status pills, approval queue cards, current step and consequential action confirmation. |
| `/app/purchase-orders` | Table, PO details, approval/dispatch/receipt timeline and immutable snapshots. |
| `/app/receipts` | Receiving form with expected/received quantities, lot/expiry and inspection; validate before post. |
| `/app/inventory` | Stock summary, availability/expiry/lot filters, movement ledger and authorized adjustments. |
| `/app/invoices` | Invoice inbox; side-by-side three-way match table (PO, accepted receipt, invoice), variance and resolution panel. |
| `/app/copilot` | Conversation rail, central chat, source/tool panel; explicit draft proposal and confirmation. |
| `/app/knowledge` | Versioned SOP library, publication status and source/permission-aware preview. |
| `/app/reports/*` | Date/branch filters, actual metric cards, charts with tables, drill-down and export status. |
| `/app/ai/jobs` | Queue health, jobs table, detail stage timeline, retry/cancel controls and sanitized traces. |
| `/app/ai/evaluation` | Baseline versus candidate comparisons, dataset/version context, slice metrics, case diff and release gate. |
| `/app/ai/config`, `/app/ai/indexes`, `/app/ai/usage` | Config versions, rollout/index status and cost/budget views; controlled publish or rollback. |
| `/app/audit`, `/app/notifications`, `/app/exports` | Dense logs, alerts and export tasks with meaningful filters and role-aware data. |

### 4.5 Complex workspace layouts

**Document review & product matching (desktop):** full-width workspace; left 36–42% for original document with page/zoom controls and evidence highlights; center/right columns for extracted rows and candidate details. On constrained widths, use a 45/55 two-pane layout with candidate drawer; on mobile use tabs Original / Fields / Candidates. Link the selected row to the evidence position and candidate list. Maintain scroll/selection when switching tabs. Never hide a hard-rule conflict behind a collapsed panel.

**Procurement sourcing:** left line list or sticky line identity, center offer matrix, right selected allocation summary or responsive drawer. Show exact pack and currency before comparing unit price. If freshness or feasibility changes, visibly invalidate the plan and require recalculation.

**Invoice reconciliation:** shared row identity with aligned columns for PO, received and invoiced values; explicit variance and exception reason. Show exact accepted quantities rather than comparing unposted receipt drafts. On mobile, show the three values within each row detail.

**Copilot:** conversation rail around 240px, chat area with messages max-width 800px, optional 320–360px evidence/tool pane. Hide the pane into a drawer on small screens. Use a sticky composer with Stop/Retry and explicit proposal confirmation. No direct privileged action without the domain authorization/confirmation required by `spec.md`.

**Long tables:** server-side sort/filter/pagination, stable scroll restoration, no layout jump on skeletons. Virtualize only where justified by measured rendering load; preserve keyboard and assistive access.

## 05 — Elevation & Depth

The source design is flat and layered by tonal surface differences, not dramatic shadow. Match that behavior.

### 5.1 Surface hierarchy

| Layer | Appearance | Usage |
| --- | --- | --- |
| L0 | White main background; warm ivory sidebar | Application foundation |
| L1 | `#F8F8F8` with 10–12px radius | Summary panel frames, stepper tracks, queue grouping |
| L2 | White inset surface, thin border only when needed | Card body, KPI content, approval detail |
| L3 | White with soft 1px border and subtle raised shadow | Interactive sticky toolbar or quick context card |
| L4 | White with popover shadow and border | Menus, selects, command palette |
| L5 | Modal/drawer surface with scrim | Consequential confirmations, focused detail |

Use one of tone difference, thin border or shadow to establish depth; do not apply all three strongly. Use 8px internal frame padding for a reference-style nested summary card, with 12–16px inside its white content. Queue cards may use a pale 4–6px outer frame around white content; avoid nested frames beyond two levels.

### 5.2 Shadows

| Token | CSS | Application |
| --- | --- | --- |
| `shadow-none` | `none` | Default cards, buttons, navigation |
| `shadow-raised` | `0 1px 2px rgb(21 23 21 / 5%)` | Optional sticky toolbar/interactive card |
| `shadow-popover` | `0 4px 16px rgb(21 23 21 / 8%)` | Select/dropdown/tooltip |
| `shadow-overlay` | `0 8px 32px rgb(21 23 21 / 12%)` | Dialog/drawer |

Focus outline is not elevation. Use visible 2px outline and 2px offset (or equally visible focus styling). Do not remove focus with CSS. Ensure focus is not clipped by scroll areas, overflow-hidden cards or sticky footers.

### 5.3 Borders and layer stacking

- Default borders: 1px solid `--border`. Use the functional `--input` color for necessary control boundaries. Error outline uses danger with text explaining the issue.
- Avoid heavy 2–4px borders unless marking focus or an important exceptional state.
- Sticky header/table layers must sit below popovers and modal overlays.
- Define a consistent stack (base 0, sticky 10, drawer/scrim 40, dialogs 50, nested popovers/tooltips via the component library's portal layer, toasts 70 as appropriate). Do not globally assign arbitrary z-index values; nested modal controls must render above their own dialog. Validate actual stacking and focus trapping.
- Toasts should not obscure the current decision or substitute for durable operation status.

## 06 — Shapes

### 6.1 Radius and geometry

| Component | Radius | Height / geometry |
| --- | ---: | --- |
| App sidebar active item | 8px | 38–40px tall |
| Button / icon-button | 6–8px | 36px default; 32px compact; 44px touch |
| Text input / search / select | 8px | 36–40px; touch 44px |
| Status filter chip | Full pill | 30–32px; larger touch target when needed |
| Status badge | Full pill or 6px | 20–24px, compact label |
| Summary card frame | 12px | Content-driven, aligned within grid |
| White inset surface | 8–10px | 12–16px padding |
| Approval/queue card | 12px | Content-driven; no fixed clipping |
| Table outer container | 10px | Subtle border, compact header |
| Stepper group | 8px | 56–64px desktop or content-driven |
| Step marker | Circle | 24–28px diameter |
| Avatar | Circle | 28–32px small; 40px detail |
| Progress track | Full pill | 6–8px tall |
| Dialog | 12px | Responsive; full-screen on small screens when needed |

Use square-ish operational controls with modest rounding. Full-pill geometry is reserved for status filters, badges, progress and avatars. Do not turn every button or card into a pill. Do not use a giant rounded outer application frame to imitate the marketing screenshot.

### 6.2 Iconography and visual language

Use Lucide outline icons consistently, usually 16px in controls and 18–20px in navigation, with 1.75–2px stroke. Standard icons: Search, Bell, Settings, LayoutDashboard, FileText, ClipboardCheck, ShoppingCart, Package, Warehouse, Users, ChartNoAxesCombined (or installed equivalent), Sparkles, Check, X, AlertTriangle, Clock, ChevronDown, ArrowRight. Verify icon names against the installed package; choose equivalent Lucide names if unavailable.

Keep icons monochrome by default. Use semantic colors only for actual status or action. Icons paired with text are decorative for screen readers; icon-only buttons have an accessible name and tooltip. Do not rely on emoji, stock pharmacy photos, decorative 3D objects, generic AI illustrations or unsupported icon sets for operational UI.

## 07 — Components

### 7.1 Component library and architecture

**Base:** shadcn/ui primitives, Tailwind, Lucide, TanStack Table, TanStack Query, React Hook Form + Zod, Recharts; accessible document viewer appropriate to supported files. Reuse the monorepo and application stack from `spec.md`. Audit the Kiranism starter, if used, and replace its visual tokens, navigation, sample auth/data and generic dashboard screens. Do not introduce a second design library.

Suggested component organization (adapt to existing monorepo paths, do not duplicate an existing component):

```text
apps/web/
  app/                         # App Router pages, layouts, route states
  components/
    ui/                        # shadcn primitives; semantic tokens
    shell/                     # AppShell, Sidebar, TopBar, TenantSwitcher
    shared/                    # PageHeader, StatusBadge, EntityLink, EmptyState
    data/                      # DataTable, FilterBar, Pagination, MetricCard
    charts/                    # StatusDonut, AllocationBar, ProgressGauge
    documents/                 # UploadDropzone, DocumentViewer, EvidenceAnchor
    matching/                  # IdentityFields, CandidateCompare, ConflictPanel
    procurement/               # ApprovalCard, ApprovalStepper, OfferMatrix
    inventory/                 # LotDetails, ExpiryStatus, MovementTable
    invoices/                  # ThreeWayMatchTable, VariancePanel
    copilot/                   # ChatComposer, SourceCitation, ToolActivity, ProposalCard
    ai-operations/             # JobTimeline, TraceSummary, EvalComparison
  lib/
    design/                    # domain-to-semantic mappings, formatting helpers
  styles/                      # global theme CSS if not already in app/globals.css
```

Backend domain states remain authoritative. Client maps typed states to presentation through an exhaustive, tested map; unknown values display a safe neutral state. Component props may carry an explicit permission and reason supplied by the application, but visual gating is never the sole authorization mechanism.

### 7.2 Primitive component contracts

| Component | Specification |
| --- | --- |
| Button | `primary` olive; `secondary` subtle neutral; `outline` white + border; `ghost` minimal; `success` explicit approval; `destructive` for destructive confirmation. 36px default, icon gap 8px, horizontal padding 12–16px. |
| Input / Search | Label above, optional icon, placeholder not a label. 36–40px high; strong focus, clear button if appropriate, helper/error text below. Global search opens a keyboard-accessible command palette. |
| Select / Combobox | Keyboard navigation, active option, actual selected label, loading/empty/error. Searchable for SKU/supplier; server-filter/paginate for large datasets. |
| Checkbox | Clear check indicator, label, indeterminate state for selection; only select eligible rows. |
| Radio / Switch | Radio for mutually exclusive visible choices; switch for immediate reversible preferences, not transaction approvals. |
| Tabs / StatusPills | Rounded active olive pill with white text; inactive white with subtle border. Counts only if accurate; use links for navigation, tab semantics for tab panels, buttons with pressed state for filters. |
| StatusBadge | Semantic foreground/background, compact text and optional icon, no arbitrary per-page colors. Must display actual domain state. |
| Tooltip | Brief help, accessible via focus; do not hide essential safety or error messages solely in tooltip. |
| Dropdown / Menu | 8px radius, compact items, separators for groups, keyboard support, destructive actions distinct. |
| Dialog / AlertDialog | Clear title, exact entity and effect, explicit confirm label, cancel, focus trap/restore. Never default focus to irreversible destructive action. |
| Sheet / Drawer | Quick detail or simple edits; ~420–560px desktop, responsive full width. Long forms or complex comparison get full page. |
| Toast | Brief success/error feedback; failures include next action if possible. Persistent job/approval status remains in actual page. |
| Skeleton | Neutral non-animated or restrained loading shape matching actual layout; reduced-motion support. |
| Progress | Determinate percentage only when backend supplies valid total; otherwise indeterminate state with current stage label. |

Buttons must include hover, pressed, focus-visible, disabled and loading variants. Preserve width during loading, prevent duplicate submit, distinguish disabled reason and errors. Do not show a successful state until backend confirms the actual operation.

### 7.3 App shell components

- `AppShell`: sidebar, header, main landmark, skip-to-content link, responsive nav behavior and route layout.
- `SidebarNav`: sections, icons, active route, authorized badge counts, collapsed state, nested routes. Persist only non-sensitive user preference such as collapsed state.
- `TopBar`: global search (Ctrl/Cmd+K), tenant/branch context, notifications, account menu. No stale cross-tenant cached data after switch; follow spec auth/data rules.
- `PageHeader`: H1, subtitle (one or two lines), contextual action(s), optional breadcrumb and status. Primary action right-aligned on desktop; wrap/stack on narrow screens.
- `FilterBar`: search, sort, relevant status/facet filters, reset, selected count/bulk controls. Keep filter/page state in URL where the spec requires. Search debounced around 250–300ms; cancel stale requests. Do not debounce consequential actions.
- `EntityLink`: descriptive name/ID, deep link to authorized resource/version. No links to unauthorized resources.

### 7.4 Approval workspace — flagship BuyOps composition

**Summary band**

1. **Approval status:** compact white inset panel within muted frame; donut around 100–112px, legend with labels/counts. Donut denominator must be defined (e.g. all approvals in selected scope/date range). If all counts are zero, show empty track and “No approvals”; never display fake percentages.
2. **Pending value:** exact total of eligible pending records with currency, scope and freshness; optional horizontal allocation bar grouped by branch/category only if data supports it. Mixed currencies require separate totals or actual backend conversion with rate/time context.
3. **Queue progress:** semicircular segmented gauge, reference-inspired, showing actual resolved/total for a defined queue scope. If session denominator is unavailable, show remaining pending count or another supported metric, not fabricated session progress. Include text and accessible data alternative.

Panels have a neutral frame, small 14px heading, 8px white inset, and comparable height (~176–200px depending on content). Align to top, not to artificial fixed heights that clip translations. Summary charts should not dominate the action queue.

**`ApprovalCard` anatomy**

| Region | Contents and styling |
| --- | --- |
| Identity | Entity name/ID, optional initials/avatar, priority badge; exact amount aligned right. Title 16–18px/600. |
| Metadata | Requestor, branch, submitted time, waiting age, short reason; 12–13px muted. |
| Stepper | Completed/current/upcoming stages from real workflow, actor and timestamp where available. |
| Impact / evidence | White bordered inset with exact totals, verified policy checks, line summary, or budget data only if supported. |
| Actions | Approve green, Reject red-outline, Request changes neutral-outline only if valid domain transition; Open details secondary. |

Card padding 16px, group gaps 12px, outer radius 12px, soft neutral surround. Keep the most important identity and amount visible without opening detail. If a stage is not permitted or data stale, disable/omit actions with an appropriate explanation according to the spec. Do not introduce “Request changes” as a new transition if the backend has no such transition; use the existing authorized correction/rejection workflow.

**`ApprovalStepper`:** show circle with check for completed, distinct numbered current step with “Current”/actor label, neutral future circles, connectors; avoid peach-only current status. Use a vertical timeline on mobile. Do not invent a fixed Team Lead → Manager → Finance chain from the screenshot; render actual backend approval policy, including varying step counts. The submitter cannot self-approve when prohibited.

**Approval interaction:** opening a confirmation shows entity, exact snapshot/revision, amount, action and reason field when required. On version conflict, show the stale-state message and reload/compare; never silently approve a changed entity. Bulk actions only for eligible items and when the backend explicitly supports them. Select-all must clearly indicate current page versus eligible results. No optimistic final approval status for financial or pharmaceutical decisions.

### 7.5 Data table and operational forms

**`DataTable`:** compact header (12–13px medium), 44–48px rows, hover `--muted`, quiet horizontal dividers, accessible sort indicator, optional sticky header and identity column. Server-side pagination (default 25 rows, options 25/50/100 where API allows), filter/sort, column visibility and stable row keys. Do not use alternating saturated backgrounds. Selected rows get a subtle olive tint with checkbox, not color alone. Render long identifiers with copy affordance; important fields remain accessible.

Catalog identity columns should include product/SKU, active ingredient(s), strength, dosage form, manufacturer, pack/unit, status and source where relevant. Row details may expand for full values. Quantity and price columns align right. Show unknown values as “Not available”/“Not provided”, not `0`. Distinguish loading, empty and filtered-empty.

**Forms:** label, optional/required indication, control, helper/error. Required marker does not replace programmatic required state. Inline validation plus summary for complex submit; focus first invalid field; preserve entered values. Use `inputmode` and locale-safe parsing where appropriate, validate all critical fields on backend. On unsaved edits, provide a leave/discard prompt when consequential. Save/publish/approve are distinct actions.

**Upload:** dashed neutral dropzone with icon and text, file picker fallback, allowed type/size from actual config, per-file progress/status, validation errors, duplicate warning, retry/remove. Drag-and-drop cannot be the only path. Display filename safely; never render untrusted file content as HTML.

### 7.6 AI document and matching components

| Component | Required UI behavior |
| --- | --- |
| `DocumentViewer` | Page selector, zoom, fit, evidence highlight, text selection where safe; show original file and page number; proper loading/unavailable. Use signed access and safe rendering per spec. |
| `EvidenceAnchor` | Source file/revision/page/row/field; clicking opens correct evidence region, keyboard accessible. No fabricated evidence reference. |
| `ExtractedField` | Raw and normalized values; editable correction where permitted; confidence type/meaning, reason, source, validation status. |
| `IdentityFields` | Active ingredient(s), strength and units, form, manufacturer, package/unit, identifier; display exact values without ambiguous abbreviation. |
| `CandidateCompare` | Original row vs exact canonical candidates; rank, score type, reason, missing/conflicting attributes, provenance. |
| `ConflictPanel` | Persistent danger/warning message identifying mismatched identity, failed rule and safe next action. |
| `ReviewDecisionBar` | Confirm exact match / Correct / Reject / Escalate as allowed, claim/lease status, revision and reason. |
| `ProcessingTimeline` | Actual stages and attempt history, errors/retry; no estimated percent without data. |

For match results, group **identity evidence** first, then retrieval score and explanation. A score labeled “similarity” is not a calibrated probability; do not convert it to “98% correct”. Use calibrated confidence only when the backend supplies that validated metric and threshold policy. Never use a high score to hide or override conflicting strength, ingredient, dosage form, or packaging.

Display field comparisons with explicit values:

```text
Source row:   Paracetamol 500 mg | pack 100
Candidate:    Paracetamol 650 mg | pack 100
Strength:     Mismatch — 500 mg vs 650 mg
Disposition:  Blocked by identity rule
Similarity:   0.92 (retrieval score, not probability)
Action:       Inspect alternatives / escalate according to policy
```

The example is illustrative, not a real product record. AI suggestions use small purple accents; verified decisions use success semantics only after authoritative confirmation. Review screen should expose evidence, candidate alternatives and the policy reason together. Never auto-select a candidate merely because it is ranked first.

### 7.7 Copilot and AI Operations

**Copilot:** neutral chat surfaces, human message lightly tinted, assistant response on white, compact AI icon. Render actual citations with source type, title, version and link. Show tool status using concise activity rows (running, succeeded, failed), sanitized inputs/outputs only when appropriate. Do not display hidden reasoning, secrets or raw system prompts. Stream text with a Stop action; recover from partial failure without implying success. Structured proposal card includes exact SKU(s), quantities, supplier, total, expiry and confirmation. Tool use never bypasses domain permissions or explicit confirmations. On unsafe or unsupported questions, show the supported next step.

**AI Operations:** job status and failure reason, trace IDs, stage durations, model/version, token usage and estimated/actual cost labels, retries, dataset/run version and measured evaluation slices. Design evaluation comparison as a baseline/candidate table with deltas, denominators, pass/fail gates and case-level evidence. A failed release gate is clear danger text, not a red chart alone. Do not claim production availability or performance from seeded demo results.

### 7.8 Chart components and numeric consistency

- `MetricCard`: label, exact or correctly formatted value, unit, date/filter scope, optional actual comparison and drill-down. No decorative “+12%” without a defined comparison.
- `StatusDonut`: actual counts, denominator, direct legend, empty state, accessible table/text equivalent.
- `AllocationBar`: stacked segments computed from real category totals; align labels and order. Avoid more than five prominent categories; group remaining categories only with visible details.
- `ProgressGauge`: semicircle with measured value, numerator/denominator, text; use track only when no total.
- `TrendChart`: real time-series, unit, time range, axis, tooltip accessible by keyboard or table equivalent; show gaps when missing, not artificial interpolation by default.

Use SVG/Recharts with responsive containers and a real fallback layout. Prefer no or restrained animation; respect reduced motion. Ensure chart tooltips do not cover essential information. Use actual API values for totals, preserve exact backend arithmetic, label rounding and freshness.

### 7.9 States, feedback and interaction motion

| State | Visual and interaction rule |
| --- | --- |
| Loading | Layout-matched skeleton, no fake counts or content |
| Empty | Clear title, why empty if known, one useful allowed action |
| Filtered empty | Preserve filters and offer reset |
| Unauthorized | Safe generic denial or hidden action consistent with backend policy |
| Offline / network error | Persistent notice, retry, last-known data marked stale if allowed |
| Dependency unavailable | Identify unavailable function without exposing secrets, offer fallback where supported |
| Queued / running | Stage, real progress where available, allowed cancellation |
| Review needed | Issue/reason, route to authorized review |
| Validation error | Inline field message + summary; preserve form values |
| Revision conflict | Stale banner, reload/compare, explicit resubmit |
| Success | Confirmed result + entity link; not before backend acknowledgement |
| Partial failure | Distinguish succeeded/failed items and retry eligible failures |
| Destructive confirmation | Exact action, target, effect and reason; no preselected irreversible action |

Micro-interactions: 120–180ms for hover/press/menus, 180–240ms for drawer and sidebar collapse, avoid bounce/parallax. Use opacity/transform for lightweight transitions; avoid layout shift. Respect `prefers-reduced-motion`; essential status changes remain visible without animation. Do not animate every table row or constantly pulse AI badges.

### 7.10 Accessibility and keyboard contracts

- All actions have accessible names; visible focus, logical tab order, Escape closes menus/dialogs, keyboard support for dropdowns/comboboxes/tabs.
- Dialogs trap focus and restore it to the trigger. Drawer should not strand keyboard users.
- Use `aria-live` politely for relevant asynchronous status; do not announce each streamed token or every polling tick.
- Data tables use real table semantics and sort states; charts have textual/table alternatives.
- Support browser zoom and narrow reflow; don't disable zoom. Test Vietnamese strings, long product names, large monetary amounts and keyboard-only flows.
- Check actual WCAG AA contrast; verify no color-only states or hidden critical fields.
- File/image preview controls must have names; evidence details remain available as text.
- All permission restrictions and irreversible confirmations must be enforced server-side as specified in `spec.md`.

## 08 — Do's and Don'ts

### 8.1 Design rules and constraints

| Do | Don't |
| --- | --- |
| Preserve the ivory sidebar, white canvas and restrained olive primary. | Revert to the starter's generic blue/teal theme, neon AI or unrelated palettes. |
| Use neutral frames with white inset content and small shadows only when useful. | Add heavy gradients, glassmorphism, dramatic shadows or huge rounded tiles. |
| Use compact hierarchy: 28px page title, 14px body, 12–13px metadata. | Build marketing hero layouts inside operational pages. |
| Use actual domain states, meaningful labels and role-aware actions. | Copy screenshot example counts, hardcode fake charts or imply unsupported features. |
| Make exact product identity and critical mismatch visible. | Hide strength/form/pack differences or equate similarity with correctness. |
| Keep AI proposals visually distinct from verified outcomes. | Color every AI output green, invent confidence or auto-approve a proposal. |
| Show source evidence, version, time and reason where relevant. | Make consequential decisions from a vague AI summary alone. |
| Validate actions, confirm consequences and handle stale data. | Optimistically mark financial approvals or match confirmation successful. |
| Reuse shadcn primitives and shared semantic components. | Create one-off components, inline hex colors or a different sidebar per module. |
| Localize strings, dates, numbers and units; handle long labels. | Use image text or fixed-width controls that clip Vietnamese. |
| Make charts readable with text and accessible alternatives. | Convey status only through pastel segments or unexplained percentages. |
| Make mobile review safe and keyboard-accessible. | Hide key identity/amount data or force mouse-only drag/drop. |
| Build original branding and licensed assets. | Reuse BuyOps/Buymed logos, copyrighted screenshot assets or unlicensed Figma files. |
| Use fixture data only via clearly identified seeded backend/demo mode. | Substitute frontend mock JSON or pretend a demo metric is production evidence. |

### 8.2 Implementation sequence (full release, not MVP)

1. Install the semantic token system, fonts, component variants and layout shell. Remove starter visual conflicts; create original wordmark.
2. Build a shared component showcase covering typography, semantic states, controls, cards, data tables, charts, confirmations and loading/error states.
3. Implement the Approvals page as the visual calibration screen; connect real authorized queue data and actions. Compare against the reference *style*, not copied pixels or sample values.
4. Apply shared layouts/components to Documents, Review and matching, then Catalog, Suppliers, Procurement, Inventory, Invoices, Copilot, AI Operations and remaining routes in `spec.md`.
5. Verify all route-specific states, responsive behavior, real data integration, accessibility and visual regression. Resolve conflicts with the spec through documented decisions.

This is an engineering dependency order inside one complete release. It does not authorize dropping features or treating unfinished routes as a separate MVP.

### 8.3 Visual QA and release checklist

The following items are required design acceptance checks, to be validated against implemented code. They are not evidence of already completed tests.

- [ ] App shell at 1440×900 has warm ivory sidebar, white canvas, olive primary and consistent spacing; no external mockup frame.
- [ ] All required routes in `spec.md` have coherent styling and real domain-driven content.
- [ ] Approvals page includes header, status filters, meaningful summary metrics, review cards, actual workflow stages and safe action hierarchy.
- [ ] Unavailable reference-only features (e.g. budgets/session progress) are omitted or replaced with supported real metrics.
- [ ] Catalog shows complete product identity, not only product names and thumbnails.
- [ ] Document viewer and review compare source, extraction and candidates with linked evidence and clear conflict reason.
- [ ] High similarity with hard identity mismatch is visibly blocked, never green or pre-approved.
- [ ] Procurement/receipt/invoice screens preserve exact amounts, quantities, revisions and reconciliation differences.
- [ ] Copilot separates suggestions, tool activity, sources and explicit draft confirmation.
- [ ] AI evaluation and operations show measured results, configuration/version, status, cost and error context.
- [ ] No stale tenant/branch content flashes after a context switch.
- [ ] Keyboard navigation, focus visibility, dialog focus management and screen-reader labels verified.
- [ ] Actual contrast audit meets target for all enabled controls and meaningful UI states.
- [ ] Layout tested at 375, 768, 1024, 1280, 1440 and 1920px widths, plus browser zoom.
- [ ] Vietnamese and English labels, long drug/supplier names and large VND amounts are not clipped.
- [ ] All meaningful status has text; chart labels/denominators/accessible alternatives present.
- [ ] Loading/empty/error/forbidden/stale/partial failure states tested; reduced motion honored.
- [ ] Buttons/filters/links actually operate; no decorative placeholder actions.
- [ ] Visual regression covers representative pages (Approvals, Catalog, Document Review, Matching, Copilot and AI Evaluation), key states and narrow/desktop sizes.
- [ ] Original branding and permitted fonts/icons/assets only; licenses and starter revision recorded.

Recommended verification: Playwright screenshots and interaction tests, automated accessibility scans plus manual keyboard/contrast/zoom review, component showcase in a development-only route or separate test harness, and backend contract tests as defined in `spec.md`. Snapshot tests should use deterministic seeded test data and explicit time/locale, not live mutable data. Do not expose internal test screens or data in production.

### 8.4 Design handoff and maintenance

- Keep `design.md` at repository root alongside `spec.md`. Add original reference attribution and starter commit/license in `docs/design/references.md` (use the user's screenshot or original source only with appropriate permission).
- When design changes, update the token/component contract once and adjust affected visual regression snapshots. Record substantial deviations with an architecture/design decision.
- Frontend acceptance requires both this design contract and `spec.md` business/security acceptance. A visually polished mockup without actual backend behavior is not done.
- If requirements conflict, protect correct business data, accessibility, authorization and pharmaceutical safety first; document the minimal visual change.
- Source: user-provided BuyOps Approvals image, visually inspected and sampled. Prior `spec.md` §14 was consulted for the stack, routes and domain constraints. No external asset or UI template has been copied into this document.

**Final direction:** PharmaMatch AI should feel like a calm, credible procurement workspace — warm ivory navigation, white content, olive actions, structured work queues, subtle pastel data visualizations and transparent AI evidence — consistently applied across the full product.
