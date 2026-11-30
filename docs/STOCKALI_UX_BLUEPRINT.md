# STOCKALI — Product & UX Blueprint

## 1. Navigation Architecture (Role-Separated, Zero Duplicate Dashboards)

### A. Customer Navigation (B2C)
Ideal journey: `SEARCH -> DISCOVER -> COMPARE -> SELECT STORE -> BUILD LIST -> SUBMIT -> TRACK -> COLLECT`

| Nav Item | Existing Route(s) | Primary Purpose |
|---|---|---|
| **Discover** | `/marketplace`, `/products/[id]` | Search by name/brand/model/barcode/typo, category chips, price comparison, local trends & highlights |
| **Nearby** | `/map`, `/stores/[id]` | PostGIS map/list store discovery, verification badge, freshness, store catalog |
| **My Lists** | `/shopping-lists` | Store-specific draft lists, shopkeeper notes, substitution decisions, pickup status & `pay_at_store` |
| **Activity & Account** | `/account` | Notification centre, OOS restock alerts, saved locations, radius, language & privacy settings |

### B. Retailer Navigation (B2B)
| Nav Item | Existing Route(s) | Primary Purpose |
|---|---|---|
| **Overview** | `/dashboard` | Daily KPIs, revenue/stock health, low-stock & OOS summary |
| **Pickup Desk** | `/retailer/operations` (Pickups tab) | Unified pickup inbox: confirm qty, mark unavailable, propose substitutions, pack/ready/collect |
| **Inventory & Batches** | `/inventory`, `/retailer/operations` | Stock movements (receive/sale/damaged/expired/return), FEFO batches, expiry alerts, stale reconfirm |
| **Catalogue & Pricing** | `/products`, `/retailer/operations` | Canonical SKU link, CSV import/export, duplicate alerts, price & margin floor controls |
| **Demand & Replenishment** | `/signals`, `/replenishment` | Aggregated search/OOS/notify demand, restock recommendations (`Accept`/`Adjust`/`Dismiss`), custom categories |
| **Promotions & Analytics** | `/retailer/operations` | Smart discount approvals, store highlight pins, pickup fulfillment & acceptance metrics |
| **Store & Staff** | `/retailer/operations` | Verification docs, opening hours, pickup policies, staff roles & permissions |

### C. Admin & Intelligence Navigation (Separated from Daily Retail Ops)
- **Admin Workspace** (`/admin`): Verification queue, store suspend/reinstate, duplicate/stale/moderation queues, support tickets, settings, immutable `audit_logs`.
- **Intelligence & Observatory** (`/forecasts`, `/research`, `/dashboard/command-center`, `/dashboard/graph-explorer`): Forecast uncertainty (`P10`/`P50`/`P90`), `F0`–`F3` model benchmarks, ABC-XYZ, Spark/Kafka/MinIO observability, GraphX networks.

---

## 2. Customer End-to-End Journey (Mermaid)
```mermaid
flowchart LR
    S["Search / Autocomplete (/marketplace)"] --> C["Compare Stores & Coverage"]
    C --> ST["Store Profile & Freshness (/stores/[id])"]
    ST --> L["Build Store List (/shopping-lists)"]
    L --> SUB["Submit Pickup (pay_at_store)"]
    SUB --> R["Retailer Confirms / Proposes Sub"]
    R --> DEC["Customer Accepts/Rejects Sub"]
    DEC --> COL["Ready -> Collect & Pay at Store"]
    C -.->|If OOS| OOS["Notify Me Subscription (/account)"]
```

---

## 3. Trust, Freshness & Availability Language Rules
1. **Six Distinct Availability States**:
   - `Shop-Confirmed (Pickup)`: Confirmed by retailer on a `PickupRequestItem` (`confirmed_qty > 0`).
   - `In Stock (Reported)`: `current_stock > reorder_point` and `updated_at <= 48h`.
   - `Low Stock (Reported)`: `0 < current_stock <= reorder_point`.
   - `Out of Stock`: `current_stock == 0` -> surfaces `Notify Me` CTA.
   - `Availability Unconfirmed`: `is_active == false` -> warns customer before adding to pickup list.
   - `Stale Inventory (>48h)`: `updated_at < now - 48h` -> amber warning badge (`"Last updated X days ago — confirm via pickup list"`).
2. **Comparison Honesty**: Never claim `"Cheapest in city"`; display `"Lowest among N participating stores"` (`comparison_coverage_count`).
3. **Sponsored vs Organic**: Every `StoreHighlight` displays either `[Data-Driven: <reason>]` or `[Sponsored]`.
4. **No Silent Substitutions**: Retailers propose `proposed_substitution`; customers must explicitly click **Accept** or **Reject** (`POST /api/v1/customer/pickups/{id}/substitution-response`).

---

## 4. Interaction States & Accessibility Gate
- **Loading**: Skeleton cards/rows on `/marketplace`, `/shopping-lists`, `/retailer/operations`, `/dashboard/graph-explorer`.
- **Empty**: Actionable empty states (e.g., `"No stores within 5 km — expand radius"` or `"No pending pickup lists"`).
- **Error**: Inline non-blocking alert banners showing HTTP error details (e.g. `409 Conflict: Insufficient stock` or `400: Invalid pickup transition`).
- **Mobile & Accessibility**: Single-column responsive cards below `768px`, explicit `<label>` associations on all inputs, keyboard-navigable forms, and `>= 4.5:1` contrast on status pills.
