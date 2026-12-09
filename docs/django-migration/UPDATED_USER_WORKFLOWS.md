# STOCKALI — Updated User Workflows (Verified on Django :8000)

## 1. Customer Local Discovery & Pickup Workflow
1. Register or log in at `/login` (`customer1` / `stockali123`) → JWT stored in `localStorage`.
2. Set city preset (Bengaluru, Hyderabad, Chennai, Mumbai, New Delhi, Pune) or coordinates on `/map` or `/account`.
3. Search products on `/marketplace` (autocomplete, category filter, INR pricing, `[SYNTHETIC]` demand tag) or inspect store availability on `/products/[id]` and `/stores/[id]`.
4. Add items to a store-specific shopping list (`/shopping-lists`), submit for **Pay-at-Store Pickup** (`DepotOrderButton`), track status (`submitted` → `accepted` → `packing` → `ready` → `collected`), respond to substitutions, or cancel.

## 2. Retailer Inventory, Pricing & Intelligence Workflow
1. Log in as `retailer1` → manage stores, upload verification documents (`/retailer/operations`, private MinIO storage), and manage inventory/FEFO batches/CSV+XLSX imports (`/inventory`).
2. Review `F2` vs `F0+` replenishment alerts (`/replenishment`), `F0`–`F3` forecasts (`/forecasts`), demand signals (`/signals`), and GraphX store-product networks (`/dashboard/graph-explorer`).
3. Manage pickup orders and observed sales in `/dashboard/sales-analytics`; stale uncollected reservations auto-expire via Celery `expire_stale_pickups_task`.

## 3. Admin Governance Workflow
1. Log in as `admin1` → review pending retailer applications, verify/suspend stores, resolve support tickets, merge duplicate products/categories, and inspect `AuditLog` on `/admin` and `/admin/workspace`.
2. Inspect low-level ORM records directly in Django Admin (`http://localhost:8000/django-admin/`).
