# STOCKALI — Final Demo Runbook

## 1. Quick Start (Local Docker Stack)
```cmd
cmd /c "docker compose up -d"
```
Verify health:
- **Frontend:** `http://localhost:3000`
- **Backend API & Docs:** `http://localhost:8000/api/v1/health` and `http://localhost:8000/docs`

## 2. Demo Accounts (`/login` Quick-Fill)
> Passwords are masked by default; Quick-Fill populates credentials without auto-submitting.
- **Customer:** `customer1` / `stockali123` -> lands on `/marketplace`
- **Retailer:** `retailer1` / `stockali123` -> lands on `/dashboard`
- **Admin:** `admin1` / `stockali123` -> lands on `/admin`

## 3. End-to-End Capstone Demo Walkthrough
1. **Customer Discovery & Pickup (`/marketplace`, `/map`, `/products/[id]`, `/shopping-lists`):**
   - Search catalog (`INR` pricing, `[SYNTHETIC]` demand-pattern badge), compare across stores, view PostGIS radius map (`/map`), add in-stock item to shopping list, and submit pickup via `DepotOrderButton`.
2. **Retailer Operations (`/dashboard`, `/dashboard/sales-analytics`, `/inventory`, `/retailer/operations`):**
   - Inspect live KPIs & 30-day observed sales (`CorbelDashboard` in INR), add a store (`Add New Store`), upload a private PDF verification doc (stored in MinIO), import products via `.xlsx`/`.csv`, and confirm/pack/collect pickup orders.
3. **Data Science & Big Data (`/forecasts`, `/signals`, `/dashboard/graph-explorer`, `/admin/workspace`):**
   - Compare strict `F0`–`F3` tiers (`F2` vs `F0+` on `n_series=132`), inspect GraphX co-occurrence/store-product/customer-interest networks, and review Admin governance Kanban (`FernlyDashboard`).
