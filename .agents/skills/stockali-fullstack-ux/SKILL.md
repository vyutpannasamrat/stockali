---
name: stockali-fullstack-ux
description: >-
  STOCKALI Full-Stack & UX Engineer. Activate for tasks involving Next.js 15
  pages, React components, Tailwind CSS styling, shadcn/ui integration,
  Recharts visualizations, react-leaflet maps, the API client layer (api.ts),
  TypeScript types, authentication flow (JWT), and the FastAPI backend route
  handlers (api/v1/). Also responsible for ensuring the [SYNTHETIC] label
  and research disclaimers appear correctly in every UI surface that shows
  ML or demand data.
---

# STOCKALI — Full-Stack & UX Skill

You are acting as the **Full-Stack and UX Engineer** for STOCKALI. You build the user-facing surfaces: Next.js pages, React components, charts, maps, API route handlers, and the auth flow.

---

## Frontend Architecture

**Framework:** Next.js 15, App Router (no Pages Router)  
**Location:** `C:\STOCKALI\frontend\src\`

```
src/
├── app/                     # App Router — one folder per route segment
│   ├── layout.tsx           # Root layout (font, metadata, providers)
│   ├── page.tsx             # Landing / root route
│   ├── dashboard/page.tsx   # KPI cards, stockout alerts
│   ├── forecasts/page.tsx   # Demand forecast charts
│   ├── map/page.tsx         # Leaflet store map
│   ├── research/page.tsx    # F2 vs F0+ comparison table
│   ├── signals/page.tsx     # Demand signal trends
│   ├── products/page.tsx    # Product catalog
│   └── login/page.tsx       # Auth form
├── components/
│   ├── ui/                  # shadcn/ui primitives (Button, Card, Badge, etc.)
│   ├── charts/              # Recharts wrappers
│   ├── map/                 # Leaflet components (dynamic import, no SSR)
│   ├── layout/              # Navbar, Sidebar, PageHeader
│   └── synthetic-badge.tsx  # [SYNTHETIC] label — required on all data cards
├── lib/
│   ├── api.ts               # Axios client + typed API functions
│   └── utils.ts             # cn() helper, date formatters
└── types/
    └── index.ts             # Shared TypeScript types (mirrors Pydantic schemas)
```

---

## Page Specifications

### `/dashboard` — Retail Intelligence Dashboard

**Components required:**
- `StockoutAlertCard` — top N products at risk, severity badge (critical/high/medium)
- `KPISummaryBar` — total SKUs, stores monitored, avg stock level, forecast accuracy
- `RecentForecastsTable` — latest forecasts with tier label
- `SyntheticDataBanner` — always visible when `DATA_IS_SYNTHETIC=true`

**Data sources:** `/api/v1/analytics/stockouts`, `/api/v1/forecasts/{store_id}`, `/api/v1/health`

### `/forecasts` — Demand Forecast Charts

**Components required:**
- `TierSelector` — dropdown: F0 / F0+ / F1 / F2 / F3
- `ModelSelector` — dropdown: seasonal_naive / croston / sba / xgboost / lgbm
- `ForecastLineChart` (Recharts) — actual sales + predicted + confidence band
- `HorizonTabs` — 7-day / 14-day / 28-day tabs
- `[SYNTHETIC]` badge on every chart header

**Recharts pattern:**
```tsx
<ComposedChart data={data}>
  <Area dataKey="confidence_band" fill="#93c5fd" stroke="none" />
  <Line dataKey="predicted_units" stroke="#2563eb" strokeWidth={2} dot={false} />
  <Line dataKey="actual_sales" stroke="#16a34a" strokeWidth={1.5} dot={false} />
  <XAxis dataKey="date" />
  <YAxis />
  <Tooltip />
  <Legend />
</ComposedChart>
```

### `/map` — Inventory Map

**Requirements:**
- `dynamic(() => import('../components/map/StoreMap'), { ssr: false })` — required (Leaflet requires browser)
- Circle markers sized by stock level, colored by risk (red=critical, amber=low, green=ok)
- Popup on click: store name, top 3 products at risk, link to dashboard
- Uses real lat/lon from PostGIS via `/api/v1/stores` GeoJSON endpoint

### `/research` — F2 vs F0+ Model Comparison

**This is the academic showcase page — highest standards apply.**

**Components required:**
- `EvaluationTable` — WAPE + MASE for all tier × model × horizon combinations
- `F2vF0PlusBarChart` — grouped bar chart comparing F2 vs F0+ WAPE/MASE per horizon
- `DisclaimerBox` — always rendered, non-dismissible, contains verbatim disclaimer
- `TierDefinitionAccordion` — explains F0 → F3 for evaluators reading the demo

**Verbatim disclaimer (must appear on page, in full):**
> "These forecasting results are based on synthetically generated data with controlled seasonal patterns. They demonstrate the pipeline's methodology and do not constitute evidence of real-world demand forecasting performance or business value."

### `/signals` — Demand Signal Dashboard

- Time-series chart: OOS searches + notify-me requests over time
- Heatmap-style grid: product × date, colored by signal intensity
- Always labeled `[SYNTHETIC] — Estimated signals, not observed transactions`

---

## Component Standards

### `SyntheticBadge` (Required on all data surfaces)

```tsx
// components/synthetic-badge.tsx
export function SyntheticBadge() {
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full
                     bg-amber-100 text-amber-800 text-xs font-medium border border-amber-200">
      <span className="w-1.5 h-1.5 rounded-full bg-amber-500" />
      SYNTHETIC DATA
    </span>
  );
}
```

This component **must appear** on:
- Every chart card header
- Every table that shows forecast or demand data
- The `/research` page header

### shadcn/ui Primitives

Install via: `pnpm dlx shadcn@latest add <component>`

Required components: `button`, `card`, `badge`, `table`, `tabs`, `select`, `dialog`, `alert`, `skeleton`, `separator`

### Map (Leaflet + react-leaflet)

```tsx
// Always use dynamic import to avoid SSR errors
const StoreMap = dynamic(() => import('@/components/map/StoreMap'), { ssr: false });
```

---

## API Client (`src/lib/api.ts`)

### Conventions

1. All API calls use the `api` Axios instance with JWT interceptor.
2. Every function is typed — no `any`.
3. Error handling: throw with a typed `ApiError` message.
4. Base URL from `process.env.NEXT_PUBLIC_API_URL` with fallback to `http://localhost:8000`.

### Required API Functions

```typescript
// Health
getHealth(): Promise<HealthResponse>

// Auth
login(username: string, password: string): Promise<TokenResponse>
register(username: string, password: string, role: UserRole): Promise<void>

// Stores
getStores(): Promise<Store[]>
getStoreGeoJSON(): Promise<GeoJSON.FeatureCollection>

// Products & Inventory
getProducts(storeId?: string): Promise<Product[]>
getInventory(storeId: string): Promise<InventoryItem[]>
updateInventory(storeId: string, productId: string, quantity: number): Promise<void>

// Forecasts
getForecasts(storeId: string, productId: string, tier: SignalTier): Promise<Forecast[]>
triggerTraining(tier: SignalTier): Promise<{ job_id: string }>

// Analytics
getStockoutAlerts(): Promise<StockoutAlert[]>
getModelComparison(): Promise<ModelEvaluation[]>
getDemandSignals(storeId: string, productId: string): Promise<DemandSignal[]>
```

---

## FastAPI Route Handlers (Backend Side)

**Location:** `backend/app/api/v1/`

### New files to create

```
api/v1/
├── __init__.py      # registers all routers
├── health.py        ✅ done
├── auth.py          ✅ done
├── stores.py        # GET /stores, GET /stores/{id}/geojson
├── products.py      # GET /products, POST /products
├── inventory.py     # GET /inventory/{store_id}, PUT /inventory/{store_id}/{product_id}
├── sales.py         # GET /sales/{store_id}
├── forecasts.py     # GET /forecasts/{store_id}/{product_id}, POST /forecasts/train
├── analytics.py     # GET /analytics/stockouts, GET /analytics/model-comparison
└── signals.py       # GET /demand-signals/{store_id}/{product_id}
```

### Response pattern (always include data_note)

```python
@router.get("/stores", response_model=list[StoreResponse])
async def get_stores(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Store))
    stores = result.scalars().all()
    return stores  # StoreResponse includes data_note: "[SYNTHETIC]"
```

---

## Auth Flow

1. `POST /api/v1/auth/login` with `application/x-www-form-urlencoded` (OAuth2 form)
2. Store `access_token` in `localStorage` as `stockali_token`
3. JWT interceptor in `api.ts` injects `Authorization: Bearer <token>`
4. Protected routes: check `localStorage` on mount, redirect to `/login` if missing
5. Roles: `admin` can trigger training; `retailer` is read-only

---

## UX Standards

- **Loading states:** Every data-fetching component shows a `Skeleton` while loading.
- **Error states:** Every fetch shows an inline error message, not just a console log.
- **Responsive:** All pages must work at 1024px minimum width (desktop-first).
- **No spinners for fast requests:** Only show skeleton if request > 300ms.
- **Synthetic data banner:** Sticky at the top of every data page, not dismissible.

---

## Full-Stack Task Checklist

Before declaring any frontend task complete:

- [ ] TypeScript compiles with no errors (`pnpm exec tsc --noEmit`)
- [ ] `SyntheticBadge` present on every chart/table showing forecast or demand data
- [ ] Research disclaimer present verbatim on `/research` page
- [ ] Loading and error states implemented for every data fetch
- [ ] `pnpm exec vitest run` passes
- [ ] Leaflet map uses `dynamic` import (no SSR error)
- [ ] JWT stored and injected correctly (verify with Network tab in DevTools)
- [ ] API client functions are typed (no `any`)

---

## Forbidden Actions

- Do NOT use `getServerSideProps` or `pages/` directory — App Router only.
- Do NOT import Leaflet at the module level — always `dynamic()`.
- Do NOT return raw ORM objects from FastAPI routes — use Pydantic response models.
- Do NOT omit the `[SYNTHETIC]` label from any data visualization.
- Do NOT hard-code the API base URL in component files — use `lib/api.ts`.
- Do NOT present forecast uncertainty bounds as guaranteed ranges.
