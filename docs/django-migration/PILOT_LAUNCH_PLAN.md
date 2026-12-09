# STOCKALI — Controlled Real-World Pilot Launch Plan

## Pilot Scope (No Fabricated Data; Real Store Onboarding)
- **Target Cohort:** 15–25 verified local stores (Kirana, Dairy, Pharmacy) + 3–5 regional distributors/suppliers + 300–500 local walk-in/repeat shoppers in one dense neighborhood cluster.
- **Technical Stack:** Existing Django `:8000` + Next.js `:3000` + PostgreSQL/PostGIS + Celery (`expire_stale_pickups_task`) + MinIO private verification docs.

## Onboarding & Support Protocol
1. **Retailer Verification:** Retailers register, submit store metadata (`POST /api/v1/retailer/stores`), and upload GST/Shop Act license via `POST /api/v1/retailer/verification/upload`; Admin approves via `/admin`.
2. **Catalog & Inventory Seeding:** Retailers import real SKUs via CSV/XLSX (`POST /api/v1/retailer/catalog/import-file`) with opening stock and reorder points.
3. **Live Operations:** Customers discover stores within `2–5 km` (`/map`, `/marketplace`), submit shopping lists (`/shopping-lists`), and collect **Pay-at-Store** orders.

## Measurable Pilot Success Criteria (90 Days)
- >= 80% weekly active store inventory reconfirmation rate.
- >= 85% pickup fulfillment rate (collected / submitted, excluding customer cancels).
- Measurable reduction in `F2` vs `F0+` forecast WAPE/MASE on real observed store sales (replacing `[SYNTHETIC]` evaluation).
- >= 25% customer 30-day repeat pickup rate.
