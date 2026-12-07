# STOCKALI UI Template Integration & Design-System Adaptation Specification

**Repository:** [vyutpannasamrat/stockali](https://github.com/vyutpannasamrat/stockali)  
**Target branch observed:** `main` (README also documents `remediation-master` as the capstone baseline; verify the working branch before implementation)  
**Document purpose:** Define how the four externally sourced UI templates are to be adapted into STOCKALI without importing unsupported product behaviour, inventing data, or creating a second disconnected application experience.  
**Status:** Planning / implementation contract — no UI implementation is authorized by this document alone.

---

## 1. Executive direction

The four templates — `CorbelDashboard`, `FernlyDashboard`, `DepotOrderButton`, and `ProductCard` — are **reference components**, not the source of truth for STOCKALI's product scope.

The integration must follow this order of authority:

1. **Existing STOCKALI product behaviour and working routes** define what the product can do.
2. **Existing backend APIs, database models, authorization rules and API client functions** define which data and actions are real.
3. **Existing STOCKALI design system and role-based experience** define how the feature must look and where it belongs.
4. The supplied templates contribute layout, hierarchy, interaction patterns and visual inspiration only.

Do not force STOCKALI to imitate a template's business logic. Instead, retain useful visual structure, replace its data and actions with STOCKALI capabilities, remove anything unsupported, and redesign gaps so the resulting UI feels native to STOCKALI.

### Non-negotiable integration rule

> Every visible metric, badge, button, chart, status, card field, filter and interaction must have a traceable STOCKALI data source or a documented, intentionally non-functional explanatory purpose. No decorative mock values, fake success states, simulated workflows presented as live, or unsupported template features may ship.

The templates must not become four isolated pages with duplicated navigation, duplicated dashboards, inconsistent styling, or separate state/data layers.

---

## 2. Repository-grounded STOCKALI baseline

The following baseline is grounded in the repository README, frontend API client, current route/page files, AppShell, theme utilities, backend analytics and retailer API code, and the feature audit. Verify current branch and re-check source files before changing code because the audit and README may describe a different baseline branch from the one being deployed.

### 2.1 Product architecture and domain

STOCKALI is a demand-aware local commerce and retail intelligence platform connecting customers to nearby stores while giving retailers inventory, sales, pickup and demand-management tools.

The repository describes:
- Customer, Retailer and Admin portals.
- Store discovery through PostGIS, including a documented 2–25 km discovery range.
- Product catalog, availability and store price comparison.
- Store-scoped shopping lists and pay-at-store pickup reservations.
- Retailer inventory management with transactional `SELECT ... FOR UPDATE` locking.
- Sales recording, stock movements, batches/FEFO, pricing, discounts, highlights and pickup operations.
- Demand signals and restock requests.
- F0–F3 forecasting and analytics.
- Kafka + Apicurio + MinIO Medallion + Spark + Scala GraphX pipeline, with optional profiles/services.
- Dual-Layer operational/intelligence UI and localization (English, Telugu, Hindi and Punjabi).

### 2.2 Existing frontend architecture

Observed source locations include:

- `frontend/src/app/` — Next.js App Router route tree.
- `frontend/src/components/layout/AppShell.tsx` — role-aware shell, navigation, theme selection, simple mode, language and session handling.
- `frontend/src/lib/api.ts` — shared Axios instance, JWT request interceptor, session-expiry handling and API functions.
- `frontend/src/lib/theme.ts` — intelligence route detection and intelligence surface/chart styles.
- `frontend/src/components/charts/` — Recharts components.
- `frontend/src/components/ui/` — feedback states and intelligence skeletons.
- `frontend/src/components/synthetic-badge.tsx` — synthetic-data badge and research disclaimer.
- `frontend/src/app/dashboard/page.tsx` — current retailer dashboard.
- `frontend/src/app/signals/page.tsx` — current demand-signals intelligence page.
- `frontend/src/app/forecasts/`, `research/`, `dashboard/command-center/`, and `dashboard/graph-explorer/` — intelligence surfaces are represented in theme/navigation configuration.

Use the established App Router, AppShell, shared API client, components, types, localization and design tokens. Do not create a parallel app shell or introduce a second API client.

### 2.3 Existing API capabilities confirmed in frontend API client

The following function names and paths were present in the inspected `frontend/src/lib/api.ts`. Recheck signatures and response types before wiring:

| Domain | Existing client function(s) | API path(s) shown in client |
|---|---|---|
| Health/auth | `getHealth`, `login`, `register` | `/api/v1/health`, `/api/v1/auth/*` |
| Store discovery | `getStores`, `getStoresGeoJSON` | `/api/v1/stores`, `/api/v1/stores/geojson` |
| Catalog | `getProducts`, `getCategories`, `getProductDetail`, `createProduct` | `/api/v1/products*` |
| Inventory | `getInventory`, `updateInventory` | `/api/v1/inventory/{storeId}*` |
| Sales | `getStoreSales`, `recordSale` | `/api/v1/sales*` |
| Signals | `recordCustomerEvent`, `createRestockRequest`, `getRestockRequests`, `getSignalsSummary` | `/api/v1/signals/*` |
| Forecasts | `generateForecasts`, `getStoreForecasts`, `getModelPerformance`, `getFeatureImportance`, `compareModels` | `/api/v1/forecasts/*` |
| Retail dashboard | `getDashboard`, `getStockoutAlerts`, `getReplenishment` | `/api/v1/analytics/dashboard`, `/stockouts`, `/replenishment` |
| Admin overview | `getAdminOverview` | `/api/v1/analytics/admin/overview` |
| Graph intelligence | `getGraphs`, `getGraphRuns`, `getGraphSummary`, `getGraphCommunities`, `getGraphSubgraph`, `getVertexNeighbors` | `/api/v1/graphs/*` |
| Customer commerce | `autocompleteProducts`, `compareProductPrices`, profile, shopping-list, pickup, notification and trend functions | `/api/v1/products/*`, `/api/v1/customer/*` |
| Retailer operations | `getRetailerPickups`, `updateRetailerPickupStatus`, batches, movements, prices, discounts, restock categories, highlights, verification and staff functions | `/api/v1/retailer/*` |
| Retailer data science | `getAbcXyz`, `getInventoryHealth`, `getAnomalies` | `/api/v1/ds/*` |
| Observability | `getObservabilityStatus`, `getSparkReconciliation`, `triggerScheduledPipeline` | `/api/v1/observability/*` |

Do not copy this table into component code as a substitute for imports. Use the typed functions that exist, amend types where necessary, and add a new client function only after confirming a real backend route and authorization contract.

### 2.4 Current dashboard facts confirmed by source inspection

The existing `/dashboard` page calls:
- `getDashboard(storeId?)`
- `getStockoutAlerts(storeId?)`
- `getStores()`
- `getRetailerPickups()`

It currently shows operational KPIs including pending pickups, low-stock/out-of-stock counts, daily and weekly sales units, 7-day revenue in INR, and active products. It also includes store filtering, pickup/inventory/replenishment navigation actions and stock alerts.

The backend `/api/v1/analytics/dashboard` implementation returns KPI values and a 30-day sales trend, including inventory value, sales units, revenue, stock counts, unmet demand signals and forecasted demand. It explicitly distinguishes observed sales from estimated demand and returns a synthetic-data note/disclaimer.

This means an imported sales dashboard must not duplicate or contradict the current dashboard without a clear information-architecture decision.

### 2.5 Two visual layers already exist

The repository implements a **Dual-Layer UI**:

- **Operational layer:** retailer/customer/admin transactional workflows, optimized for clarity, task completion and accessible contrast. The current retailer dashboard is light-surface oriented.
- **Intelligence layer:** forecasts, demand signals, research, command center and graph explorer. `frontend/src/lib/theme.ts` currently defines dark slate surfaces and cyan focus/chart accents; `AppShell` selects the layer using explicit theme or intelligence routes.

The four template integrations must respect this architecture, not flatten all roles and routes into one generic dashboard.

---

## 3. Inventory of the four template references

The following is the intended use of each template based on the names and the earlier integration brief. Before implementation, inspect the actual template source, prop types, screenshots and CSS. Do not assume fields or behaviour not explicitly present in the source.

| Template | Intended STOCKALI scope | Integration principle |
|---|---|---|
| `CorbelDashboard` | Retailer sales / analytics composition | Reuse the strongest dashboard layout and charts, but use live STOCKALI analytics APIs and avoid duplicating the core retailer overview. |
| `FernlyDashboard` | Retailer intelligence / secondary dashboard composition | Map its panels to real STOCKALI demand, forecast, replenishment, inventory-health or operational insight capabilities; remove unsupported panels. |
| `DepotOrderButton` | A reusable commerce/pickup action pattern | Adapt to the existing customer shopping-list/pickup lifecycle or retailer pickup desk only where that action belongs. Do not add a parallel order model. |
| `ProductCard` | Shared product presentation pattern | Adapt to existing product/catalog/store availability/price data and role-specific actions. Retain existing product identity and authorization rules. |

### 3.1 Template source audit required

Before coding, create an internal inventory for each template:
- Component source path and current imports.
- Props, data model and callback signatures.
- Every static/mock data object and hard-coded label.
- Every visible field, badge, chart, filter, action and empty state.
- Every external dependency and CSS/token namespace.
- Responsive breakpoints and interaction behaviour.
- Any template-specific assumptions about currency, locale, user role, order state, inventory semantics or product fields.

No component should be ported before this audit is complete.

---

## 4. Where each template belongs

### 4.1 CorbelDashboard — sales analytics

**Recommended route decision:** keep Corbel's sales-analytics experience as a distinct, discoverable retailer sub-route inside the existing `AppShell`, at `/dashboard/sales-analytics`, rather than replacing the current `/dashboard` page outright.

Reasoning:
- `/dashboard` already has an established role in the retailer navigation and is built around immediate operations: pickups, stock health, sales summary and alerts.
- The existing backend dashboard response already supplies an operational KPI summary and 30-day trend.
- A distinct sales-analytics route gives Corbel room for deeper period selection, revenue/sales trends, product/category breakdowns and drill-downs without destabilizing the operational home.
- It avoids making the current dashboard a second copy of the same charts and KPIs.

**Important qualification:** the repository tree inspection did not find `frontend/src/app/dashboard/sales-analytics/page.tsx` on the inspected `main` branch. The user-provided integration brief says the Corbel route is intended at this path. Check the correct working branch (README references `remediation-master`) and template import branch before creating or modifying it.

**Suggested information architecture:**
- `/dashboard`: operational retailer overview; keep its current purpose.
- `/dashboard/sales-analytics`: deeper sales analytics built from verified live data.
- Keep both within the retailer `AppShell`; ensure role guards and active navigation state are correct.
- Add a navigation entry only if it fits the retailer navigation hierarchy and responsive layout.

**Candidate live source:** `getDashboard(storeId?)` returns `sales_trend_30d` plus revenue/sales KPI values. `getStoreSales(storeId, params?)` is available for store-scoped sales data. Inspect response shape and route authorization before adding charts. Use the existing analytics route(s) only; do not invent an endpoint.

**Currency:** display monetary values in Indian Rupees (₹) using a shared INR formatter (for example, `Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" })`). Do not append a rupee sign to unit counts. Keep the chosen display locale consistent with STOCKALI's language setting where appropriate.

### 4.2 FernlyDashboard — intelligence overview

Treat Fernly as a **layout/panel library**, not a second dashboard product.

Possible panel destinations, subject to confirming each field and API:
- Demand signal volume and unmet-demand summaries: existing signals functions/page.
- Forecast overview/model tier summaries: existing forecast functions and forecast routes.
- Stockout risk/replenishment: analytics stockout and replenishment functions.
- Inventory health / ABC-XYZ / anomalies: existing retailer DS functions.
- Graph relationship insights: existing GraphX API and graph explorer.
- Operational pickup or inventory shortcuts: link to existing workflows, not duplicate them.

**Route guidance:** if Fernly is predominantly retailer-operational, place selected panels in the existing `/dashboard` or `/dashboard/sales-analytics` according to the panel's purpose. If it is predominantly analytical, place it in the existing intelligence area (e.g. command center) and keep the intelligence theme. Do not create a new route merely to preserve a template name.

Use one panel per actual capability and preserve the distinction between observed business records and model-derived estimates.

### 4.3 DepotOrderButton — commerce and pickup actions

Identify whether the template's CTA represents:
- Customer: add to shopping list, submit shopping list, reserve/request pickup, view pickup state.
- Retailer/staff: accept, pack, mark ready, collect/close, decline/cancel a pickup request.

These are distinct role-specific actions and must not be collapsed into a generic “Order” action.

Use the existing customer shopping-list/pickup API functions or retailer pickup functions, as appropriate. Confirm allowed status transitions and permission checks in backend route code before mapping button states.

Requirements:
- Button text must reflect the real next action.
- Disabled/loading/success/error states must come from the actual request lifecycle.
- Never show “Order placed”, “Reserved”, “Ready” or “Collected” until backend success confirms that state.
- Prevent duplicate submissions and protect against double-click/race conditions.
- Display stock availability and pickup details only when the relevant API response provides them.
- Use existing API error handling and feedback components.
- Do not invent delivery, shipping, payment processing or shipment tracking if the product's current workflow is pay-at-store pickup.

### 4.4 ProductCard — shared product surface

Use the template as a visual pattern for the product surfaces already in STOCKALI (catalog, marketplace, search results, store detail, price comparison, shopping lists), but create one reusable STOCKALI-owned component with role-aware variants only when necessary.

Candidate real fields (only when present in the API response):
- Product name, image, SKU, category and unit.
- Store identity / selected store.
- Current availability and stock status.
- Selling price and price comparison.
- Discount or highlight information.
- Quantity / list controls.
- Synthetic-data/provenance annotation where needed.

Do not assume all of these are returned by every product endpoint. Define explicit typed view models and map endpoint responses at the page/data boundary.

Customer variant: discovery, comparison and shopping-list/pickup actions.

Retailer variant: product/store inventory context, stock and pricing management links/actions.

Admin variant: moderation or catalog administration only if that permission and workflow exist in the backend.

Do not show retailer-only cost, supplier or internal inventory information to customers.

---

## 5. Data truth and feature reconciliation rules

Every template element must be classified before adaptation.

| Classification | Meaning | Required treatment |
|---|---|---|
| A — Implemented & verified | Backend + frontend workflow exists and is tested | Wire to the real API and preserve role/tenant boundaries. |
| B — Implemented backend, missing/incomplete UI | Backend behaviour exists, UI is absent or incomplete | May be surfaced only after confirming API contract, authorization and tests; identify it as a UI completion, not a new backend feature. |
| C — Partially implemented | Some workflow exists but a known limitation remains | Show only the supported part; mark limitation honestly or omit the section. |
| D — Demo/simulated | Works only with demo logic or synthetic simulation | Label clearly; never imply production integration. |
| E — Not implemented / out of scope | No supported backend/workflow exists | Remove from template or replace with a supported STOCKALI capability. |
| F — Unknown/unverified | Source has not been inspected or behaviour cannot be proven | Do not implement as live; investigate before deciding. |

### 5.1 Known limitations that must not be disguised

The repository feature audit records the following examples. Revalidate against the target branch before implementation:

- Customer OTP/contact verification uses a demo OTP path; no live SMS/SMTP gateway is configured.
- Retailer verification documents are currently stored as document references/metadata; binary file upload to object storage is not established by that audited implementation.
- Product CSV import is supported in the audited scope; Excel `.xlsx` parsing is not.
- Store onboarding UI is incomplete even though backend store creation exists.
- Store-specific custom product listings have an identified gap.
- Pickup cancellation/expiry is manually supported; scheduled automatic expiry is not implemented in the audited baseline.
- External SMS/push integrations are excluded or not implemented in the audited scope.
- Supplier portal is explicitly out of scope.
- Redis is intentionally omitted from the documented stack/budget.
- ML/demand data is synthetic; research disclaimer and provenance labels are mandatory.
- The Spark setup documented in the audit is single-node/local execution, not a distributed multi-node cluster.

These limitations are examples of how template mock features must be treated. Never “complete” a mock card by creating a frontend-only simulation that looks real.

### 5.2 Placeholder policy

A disabled/coming-soon placeholder is allowed only when:
- the feature is approved in the product scope,
- users need to understand that it is intentionally unavailable,
- it does not imply that an action can be completed,
- it includes concise and accurate status copy.

Otherwise, remove the feature entirely. Do not leave fake charts, zero-filled KPIs, dummy orders, fake customer avatars, fake reviews, fabricated stock counts or arbitrary percentages.

---

## 6. Visual design system — STOCKALI owns the final appearance

**All four template components must be fully re-skinned.** Their original visual identity is not to coexist with STOCKALI.

The existing template namespaces — `--cb-*`, `--fy-*`, `--chatcn-*` — are implementation details of the source templates. They must not remain as competing independent palettes.

### 6.1 Design direction

STOCKALI's design language should communicate:
- Trustworthy local retail operations.
- Clear action priority and inventory status.
- Data-rich analytical capability without visual clutter.
- Consistency between customer, retailer and admin experiences.
- A clear separation between operational and intelligence surfaces.

Core color families:
- **Slate / neutral:** page surfaces, typography, borders, data tables.
- **Blue:** primary navigation, links and primary actions.
- **Emerald:** success, healthy inventory, completed states and positive operational signals.
- **Dark cyan:** intelligence accents, focus rings, analytical selection and chart highlights.
- **Amber / red:** warnings and stock risk, used semantically rather than decoratively.

Do not choose arbitrary colors from the reference templates. Reuse the repository's existing Tailwind palette where it already matches the desired semantics.

### 6.2 Existing theme utilities

The inspected `frontend/src/lib/theme.ts` currently defines:
- Intelligence card: `bg-slate-900 border border-slate-800 rounded-xl text-slate-100`.
- Intelligence subcard: `bg-slate-950/70 border border-slate-800 rounded-lg text-slate-200`.
- Intelligence input: slate-950 background, slate-700 border, cyan-500 focus ring.
- Chart grid: `#1e293b`, axis: `#94a3b8`, dark tooltip: `#0f172a`.

The existing AppShell uses a light slate operational canvas and a dark slate intelligence canvas, with blue active navigation and role-based navigation. Preserve and extend this deliberate dual-layer approach.

### 6.3 Proposed semantic token contract

Centralize tokens in the existing theme/global CSS architecture. Names below are proposed semantic aliases, not a claim that each token already exists. Reconcile them against `globals.css`, Tailwind config, theme utilities and AppShell before defining duplicates.

| Semantic token | Operational layer | Intelligence layer | Intended use |
|---|---|---|---|
| `--stockali-bg` | slate-50 / white | slate-950 | Page canvas |
| `--stockali-surface` | white | slate-900 | Main cards |
| `--stockali-surface-muted` | slate-100 | slate-950/70 | Nested surfaces |
| `--stockali-text` | slate-900 | slate-100 | Primary text |
| `--stockali-text-muted` | slate-500/600 | slate-400 | Secondary text |
| `--stockali-border` | slate-200 | slate-800 | Dividers and outlines |
| `--stockali-primary` | blue-600 | blue-500/600 | Primary action/active state |
| `--stockali-primary-hover` | blue-700 | blue-400/600 | Hover |
| `--stockali-success` | emerald-600 | emerald-400 | Healthy/success |
| `--stockali-intelligence` | dark cyan/teal accents | cyan-400/500 | Analytical emphasis |
| `--stockali-warning` | amber-600 | amber-400 | Low-stock / caution |
| `--stockali-danger` | red-600 | red-400 | Critical stock / destructive |
| `--stockali-focus` | blue-500 | cyan-500 | Keyboard focus |

Use actual CSS custom properties or Tailwind theme extensions in one source of truth. Components should consume semantic tokens/classes instead of embedding hex values.

### 6.4 Template token migration

Create a translation map for every source variable discovered during template audit:

- `--cb-*` → STOCKALI semantic token.
- `--fy-*` → STOCKALI semantic token.
- `--chatcn-*` → STOCKALI semantic token.

Do not perform a blind string replacement. Several source variables may map to the same semantic token; one source variable may also need different values in operational and intelligence contexts.

Implementation rules:
1. Inventory every CSS variable and all its usages.
2. Assign a semantic meaning (surface, text, border, primary, success, etc.).
3. Map to the STOCKALI token contract.
4. Remove dead/orphan source tokens after the component is migrated.
5. Verify no source-template color is leaking through inline styles, SVG fills, chart props, gradients, hover states, focus rings or dark-mode overrides.
6. Preserve meaningful status semantics; do not recolor warning/error into brand colors.
7. Check WCAG contrast and keyboard focus visibility.

### 6.5 Typography, shape, spacing and motion

- Preserve STOCKALI's current font stack and established text hierarchy unless there is a documented reason to change it.
- Normalize card radius, input/button heights, table density, shadows, borders and spacing across all four imports.
- Ensure controls retain minimum 44px target sizing where interactive.
- Avoid excessive gradients, glows, glass effects and shadows that make the imported templates visually foreign.
- Keep motion subtle and respect reduced-motion settings.
- Use shared button, card, badge, input, skeleton, table and feedback primitives where possible.

### 6.6 Chart styling

Charts must use a shared STOCKALI palette and the existing Recharts conventions:
- Observed sales and actual records: operational/neutral or clearly distinct series.
- Forecast values: intelligence blue/cyan.
- Positive outcomes: emerald.
- Warning/risk series: amber/red.
- Grid, axes, tooltips and legends must match the current route theme.
- Never use color as the only means of communicating status.
- Distinguish historical observed sales, forecasts and model estimates in labels and legends.
- Keep the `[SYNTHETIC]` label and research disclaimer wherever required.

---

## 7. Component-by-component adaptation contract

### 7.1 CorbelDashboard

**Retain:**
- Layout hierarchy, chart composition, responsive grid, useful filters and visual grouping where appropriate.

**Replace:**
- Static metrics with typed values derived from `getDashboard` and/or `getStoreSales`.
- Template currency with INR.
- Mock timelines with actual date buckets from the API response.
- Hard-coded store names with the authenticated retailer's accessible stores and selected store filter.
- Fake loading/empty states with STOCKALI feedback states.

**Remove unless an inspected backend proves support:**
- Arbitrary conversion rates, unsupported payment methods, fake orders, refunds, average order value, customer lifetime value, conversion funnel, marketing attribution, gross-margin calculations or other e-commerce metrics that are not represented by the real STOCKALI API.
- Fake export actions and filters that do not work.
- Fake live/real-time indicators.

**Data rules:**
- Confirm whether the returned revenue is gross/net and what date window it covers before naming the metric.
- Never infer margin from revenue unless cost and matching accounting semantics are available.
- Date filters must be implemented against supported API query parameters; do not make a client-side control that silently filters only the currently loaded subset while implying server-side completeness.
- Empty periods should show a real no-data state, not a fabricated zero trend.

### 7.2 FernlyDashboard

**Retain:**
- Useful panel layout, hierarchy, visual grouping and responsive composition.

**Map panels only to real capabilities:**
- Forecast panel → forecast API, including model tier/name and horizon.
- Demand panel → signals summary/series.
- Inventory risk → stockout alerts / inventory health.
- Replenishment → replenishment recommendations.
- Model quality/research → model performance/evaluation functions.
- Graph/network insights → existing GraphX functions only in a route designed for intelligence.

**Remove:**
- Template-specific commerce/customer analytics with no STOCKALI source.
- Fictional automation scores, AI recommendations, growth rates or risk scores.
- Mock activity feed, fake alerts or fake model confidence.
- Duplicate operational dashboard panels if the same data/action already exists on `/dashboard`.

**Synthetic data:** display provenance on every ML/demand-derived visualization and preserve the full research disclaimer in the appropriate research surface.

### 7.3 DepotOrderButton

**Retain:** button geometry, hierarchy, micro-interaction and responsive behaviour where it fits STOCKALI.

**Replace:** all callbacks and state with actual API operations in the existing customer or retailer journey.

**Remove:** unsupported delivery/shipping/payment workflow, fake availability reservations, mock quantity counters, client-only order IDs, fabricated confirmation state.

**Acceptance:** a test must prove the click calls the correct existing STOCKALI action, respects authentication/role, handles request failure, prevents duplicate submission and reflects the backend-confirmed state.

### 7.4 ProductCard

**Retain:** visual product hierarchy, image layout, price emphasis and card responsiveness.

**Replace:** data and actions with typed STOCKALI product/store response mapping.

**Remove:** unverified stars/reviews, fabricated seller ratings, fake stock, shipping promises, unsupported variants, fake discount urgency, false “popular” badges and unsupported wish-list/cart operations.

**Acceptance:** test customer and retailer contexts separately, including missing image, missing optional data, out-of-stock state, long names, INR formatting, and mobile/tablet/desktop layouts.

---

## 8. API and state integration requirements

1. Use the existing `api` Axios instance from `frontend/src/lib/api.ts`; do not use raw fetch/axios instances in imported templates.
2. Preserve JWT handling and session-expiry behaviour.
3. Use existing API functions wherever possible.
4. Confirm API route, response shape, error codes, role requirements, store scope and mutation semantics in backend source before wiring.
5. Add TypeScript interfaces for response payloads; remove template `any` wherever practical.
6. Keep API response mapping separate from presentation components.
7. Do not embed backend-specific field names throughout the template tree; map them once to stable view models.
8. Keep loading, empty, partial-data, forbidden, error and success states distinct.
9. Use abort/cancellation or stale-response guards for changing filters where appropriate.
10. Enforce server-side authorization; hiding a button is not authorization.
11. Do not use demo seed records as hard-coded client fixtures.
12. Never ship secrets, service credentials or privileged backend logic to the browser.

### Data freshness

Only label a panel “live” or “real-time” if the architecture actually provides that freshness guarantee. Otherwise show the timestamp or a neutral “Last updated” label derived from a real response timestamp, or omit it.

### Provenance and synthetic-data handling

- Show `[SYNTHETIC]` on ML, forecasts, synthetic demand signals and any synthetic dataset-derived visualization, as required by STOCKALI's full-stack UX standards.
- Do not imply that generated/synthetic demand is observed customer demand.
- Keep observed sales, customer events, inferred signals and model forecasts distinct in labels, chart legends and metric definitions.
- Preserve the approved research disclaimer verbatim on the research surface.

---

## 9. Route, role and navigation rules

- All retailer template pages must render inside the established `AppShell` and use retailer role/access controls.
- Customer product and pickup surfaces must remain within customer portal navigation and customer authorization.
- Admin-only features must remain in the Admin portal.
- Intelligence pages must use the dark intelligence theme via existing route/theme logic; operational routes must use the operational theme.
- Do not add duplicate sidebars, headers, breadcrumbs or language controls from source templates.
- Do not assume the template's role/tenant model matches STOCKALI's role-based and store-scoped authorization model.
- Preserve simple mode, localization and responsive mobile navigation.
- Any new route must be registered in the App Router and navigation only where justified by the information architecture.

---

## 10. Recommended implementation phases

**Recommendation: do not choose “theme first” or “data wiring first” as mutually exclusive. Use a short foundation phase followed by vertical slices.** Establish the shared STOCKALI token mapping and component shell before detailed data wiring, then integrate each component with its real data and final visual styling together. This prevents implementing all template logic around the wrong visual or information architecture and prevents polishing dead/mock panels.

### Phase 0 — Source and product audit (mandatory)

- Confirm exact branch and commit.
- Locate all four template source files and screenshots.
- Inspect all props, CSS variables, mock data, interactions and dependencies.
- Inspect STOCKALI pages, API client, backend routes/schemas, tests and feature audit.
- Create a template-to-feature traceability matrix.
- Mark each visible element A–F using Section 5.
- Decide which template panels are retained, merged, replaced or removed.

**Exit condition:** no unknown metric/action remains in the proposed UI without an owner/source decision.

### Phase 1 — Design-system foundation

- Confirm existing global CSS, Tailwind config, `theme.ts`, AppShell theme behaviour and UI primitives.
- Establish semantic STOCKALI tokens for both visual layers.
- Map all `--cb-*`, `--fy-*`, `--chatcn-*` values to semantic tokens.
- Normalize typography, borders, radius, spacing, shadows, focus and chart styling.
- Remove template-specific branding and token leakage.

**Exit condition:** all four templates render in STOCKALI visual language using the correct operational/intelligence theme, with no mock behaviour yet presented as production.

### Phase 2 — Integrate Corbel sales analytics

- Keep `/dashboard` as operational overview.
- Add/confirm `/dashboard/sales-analytics` under AppShell.
- Wire live analytics/sales functions.
- Confirm all monetary definitions and date windows.
- Add INR formatting, filters only where API supports them, loading/error/empty states and accessibility.
- Remove unsupported metrics/actions.

**Exit condition:** all displayed values trace to API response fields and the page does not duplicate the operational overview.

### Phase 3 — Integrate Fernly panels

- Map panels to existing forecasts, signals, replenishment, inventory health and graph capabilities.
- Place panels into existing dashboard/intelligence surfaces based on role and intent.
- Remove unsupported/mock-only panels.
- Add provenance labels and research disclaimer where required.
- Avoid duplicate charts and duplicated API requests.

**Exit condition:** every panel has a traceable source and meaningful user action or analytic purpose.

### Phase 4 — Integrate DepotOrderButton

- Map customer vs retailer actions explicitly.
- Reuse the current pickup/list lifecycle and API functions.
- Validate state transitions and permissions.
- Add duplicate-submit protection and request feedback.

**Exit condition:** end-to-end tests validate the backend-confirmed state transitions.

### Phase 5 — Integrate ProductCard

- Create a shared, typed STOCKALI product card.
- Add role-aware customer/retailer compositions without exposing private retailer fields.
- Connect existing catalog/store availability/pricing actions.
- Remove unverified social-proof and commerce claims.

**Exit condition:** component works across all intended contexts with verified data and responsive behaviour.

### Phase 6 — Regression, accessibility and visual QA

- Run TypeScript, Vitest and existing end-to-end checks.
- Compare screenshots at desktop/tablet/mobile breakpoints.
- Check dark/light theme consistency.
- Check keyboard navigation, focus, labels and contrast.
- Check all buttons and filters.
- Verify no template mock data or unused source tokens remain.
- Verify synthetic provenance and disclaimer.
- Recheck user roles and store isolation.

---

## 11. Template-to-STOCKALI traceability matrix

Complete and maintain this table during implementation:

| Template element | Target STOCKALI route/component | Real API/data source | Role | Status A–F | Action |
|---|---|---|---|---|---|
| Corbel KPI cards | `/dashboard/sales-analytics` | `getDashboard` / verified fields | Retailer | F until field mapped | Keep only valid metrics |
| Corbel sales trend | `/dashboard/sales-analytics` | `getDashboard.sales_trend_30d` or `getStoreSales` | Retailer | F until response verified | Replace mock series |
| Corbel unsupported marketing metrics | None | None confirmed | None | E unless proven | Remove |
| Fernly forecast panels | Existing forecast surface | `getStoreForecasts`, model performance/evaluation | Retailer/Admin as backend allows | F until permission and schema verified | Map or remove |
| Fernly demand panels | `/signals` | `getSignalsSummary`, restock requests | Retailer/Admin as backend allows | A/B pending detailed QA | Reuse existing signals semantics |
| Fernly inventory risk | Dashboard/replenishment | stockout/replenishment/DS APIs | Retailer | A/B pending exact panel mapping | Reuse existing APIs |
| Depot customer action | Marketplace/product/list | customer shopping-list and pickup functions | Customer | F until transition mapped | Wire real action |
| Depot retailer action | Retailer operations pickup desk | retailer pickup functions | Retailer/Staff | F until transition mapped | Wire real action |
| ProductCard customer content | Marketplace/catalog/store pages | product/store/price comparison APIs | Customer | F per field | Typed customer view model |
| ProductCard retailer content | Inventory/catalog | inventory/product/price functions | Retailer | F per field | Typed retailer view model |

**A/B/C statuses must be based on actual source/tests, not this example table.** Update every row with file path, function name, test and implementation PR/commit when known.

---

## 12. Acceptance criteria — definition of done

### Product/data correctness
- [ ] Every visible metric traces to a real API response field.
- [ ] Every action calls a supported backend operation.
- [ ] No template mock data, fabricated KPI or fake status remains.
- [ ] No unsupported feature is implied by labels, icons or disabled controls.
- [ ] INR formatting is correct for every money field.
- [ ] Observed sales, synthetic data, demand signals and forecasts are clearly differentiated.
- [ ] API errors and permission failures are visible and recoverable.
- [ ] Tenant/store scoping is enforced by backend, not just frontend filters.

### Design
- [ ] All four components use STOCKALI semantic tokens.
- [ ] All `--cb-*`, `--fy-*`, and `--chatcn-*` source variables are mapped or removed.
- [ ] Operational pages retain the intended operational visual layer.
- [ ] Intelligence pages retain the dark slate/cyan intelligence layer.
- [ ] No external template branding or palette leaks into production.
- [ ] Focus, hover, active, disabled, warning, error and success states are styled consistently.
- [ ] Charts use shared STOCKALI colors and truthful legends.

### Engineering
- [ ] Existing `AppShell`, API client, auth and localization are reused.
- [ ] TypeScript passes with explicit response/view model types.
- [ ] Vitest passes.
- [ ] Relevant Playwright/E2E tests pass.
- [ ] Loading/empty/error/forbidden states exist.
- [ ] No duplicated API client, duplicate global style system or unnecessary new dependency.
- [ ] All routes work on refresh and direct navigation.
- [ ] Customer, retailer, staff and admin boundaries are tested.

### Documentation
- [ ] Traceability matrix completed.
- [ ] Removed/replaced template elements listed with reasons.
- [ ] New APIs, if any, documented with backend proof and tests.
- [ ] Screenshots recorded for operational and intelligence contexts.
- [ ] Known limitations are explicitly documented.

---

## 13. Implementation prompt for the coding agent

Use the following as the controlling prompt when asking an agent to implement this work:

> You are modifying the existing STOCKALI repository. Read this document completely before making changes.
>
> The four supplied templates (`CorbelDashboard`, `FernlyDashboard`, `DepotOrderButton`, and `ProductCard`) are visual/layout references only. STOCKALI's existing product scope, backend APIs, database models, authorization rules, routes, API client, AppShell, localization and design system are authoritative.
>
> First inspect the actual template source files and the current STOCKALI branch. Build a complete inventory of every visible field, metric, chart, button, filter, state, mock record, hard-coded label, CSS variable and external dependency. Then inspect the actual STOCKALI frontend and backend implementation. Do not infer API support from a mock template or from this document's candidate mapping.
>
> For every template element, decide whether it is implemented and verified, implemented backend with missing UI, partially implemented, simulated, unimplemented/out of scope, or unknown. Wire only proven capabilities. Replace mock data with real typed STOCKALI API responses. Remove unsupported template sections or replace them with an existing STOCKALI capability that serves the same user need. Never invent a feature, metric, response field, backend endpoint, order state or success result.
>
> Keep the current retailer `/dashboard` focused on operational overview. Prefer a separate `/dashboard/sales-analytics` Corbel page inside the existing `AppShell` for deeper sales analysis, provided this route is appropriate on the active branch. Do not replace the operational dashboard without evidence that a deliberate information-architecture migration is required.
>
> Adapt Fernly panels into existing STOCKALI dashboard/intelligence surfaces only where the required APIs and permissions exist. Adapt DepotOrderButton to the existing customer shopping-list/pickup or retailer pickup lifecycle; do not introduce a new order/payment/delivery workflow. Adapt ProductCard to the actual catalog/store data and role-specific fields; never expose internal retailer-only data to customers.
>
> Fully replace the templates' original colors. Map all `--cb-*`, `--fy-*`, and `--chatcn-*` variables into one STOCKALI semantic token system. Preserve the established dual visual language: operational slate/light surfaces with blue primary actions and emerald success; intelligence dark slate surfaces with cyan analytical accents. Use amber/red only for semantic warning/risk. Ensure every component responds to the route's existing theme.
>
> Reuse the existing shared Axios API client, JWT/session handling, AppShell, localization, feedback states, chart conventions and synthetic-data components. Do not create parallel navigation, token systems or API clients. Preserve INR currency formatting, role/store isolation, data provenance and the required research disclaimer.
>
> Work in phases: source audit and traceability first; token foundation next; then integrate and test one template at a time. Avoid broad unrelated refactors. Before each implementation slice, identify exact files to change and the real API functions/routes involved.
>
> After implementation run TypeScript, Vitest and applicable end-to-end/accessibility checks. Inspect the final diff. Report each template element retained, adapted, replaced or removed, with the API/source and test evidence. If a feature cannot be truthfully wired to an existing backend capability, remove it rather than simulate it.
>
> Do not claim completion for untested behaviour. Do not alter backend business logic or database schema solely to preserve a template mock feature. Any truly required new backend capability must be separately justified against STOCKALI's product scope and approved before implementation.

---

## 14. Decisions recorded

1. **Corbel route:** retain it as a distinct retailer sales-analytics sub-route inside `AppShell`; keep `/dashboard` as the operational overview. Revisit only if an explicit information-architecture review supports replacing or embedding it.
2. **Implementation order:** perform a mandatory source audit, then establish the STOCKALI semantic token foundation, then wire each template in vertical slices. Do not do a cosmetic-only re-skin of unsupported template panels and do not wire mock template data into a backend that does not support it.
3. **Feature authority:** existing and tested STOCKALI behaviour wins over template features. Unavailable template-only features are removed or replaced by an existing STOCKALI feature serving the same purpose.
4. **Theme authority:** one unified STOCKALI token system, with the existing operational/intelligence dual-layer distinction. The four template palettes are fully superseded.

---

## 15. Source files to re-check on implementation branch

- `README.md`
- `.agents/skills/stockali-fullstack-ux/SKILL.md`
- `frontend/src/components/layout/AppShell.tsx`
- `frontend/src/lib/api.ts`
- `frontend/src/lib/theme.ts`
- `frontend/src/app/dashboard/page.tsx`
- `frontend/src/app/signals/page.tsx`
- `backend/app/api/v1/analytics.py`
- `backend/app/api/v1/retailer.py`
- `docs/STOCKALI_COMPLETE_FEATURE_AUDIT.md`
- `docs/STOCKALI_FEATURE_TRACEABILITY.csv` (if present on target branch)
- The actual source locations for all four imported templates.
- Global styles and Tailwind config (inspect current paths; do not assume names).
- Existing frontend unit, integration and Playwright tests.

**Important repository observation:** `ui_template_integration_plan.md` was not found at the root of the inspected `main` branch. The README identifies `remediation-master` as the capstone baseline. Confirm the working branch before implementation and reconcile any branch differences instead of assuming that the main-branch tree represents the developer's current checkout.
