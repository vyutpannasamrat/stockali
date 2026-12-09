# Phase 4 Frontend API Client Audit

## Audit Scope
Inspected `frontend/src/` (`findstr` for `8000`, `NEXT_PUBLIC_API`, `fetch(`, `axios`), `frontend/next.config.mjs`, `frontend/package.json`, and all 705 lines of `frontend/src/lib/api.ts`.

## Findings
- **HTTP Client:** Single centralized Axios instance `api` in `frontend/src/lib/api.ts` using `process.env.NEXT_PUBLIC_API_URL` (fallback `http://localhost:8000`).
- **`fetch()` Usage:** `0` direct `fetch()` calls in `frontend/src/`.
- **Hardcoded URLs:** Only the fallback in `src/lib/api.ts:6`, `next.config.mjs:8`, and `src/test/smoke.test.ts:10` (all guarded by `process.env.NEXT_PUBLIC_API_URL`).
- **Auth & JWT Interceptor:** Request interceptor attaches `Authorization: Bearer <stockali_token>` from `localStorage`; response interceptor clears session and dispatches `stockali:session-expired` on `401`. Login sends `application/x-www-form-urlencoded` to `/api/v1/auth/login`, compatible with Django DRF's default `FormParser`.
- **File Transfers:** `uploadVerificationDoc` (`/api/v1/retailer/verification/upload`) and `importCatalogFile` (`/api/v1/retailer/catalog/import-file`) use `multipart/form-data`, both implemented in Django.
- **API Contract Parity Fixes:**
  - `GET /api/v1/products/compare`: `api.ts` sends `product_id`; Django `product_compare_view` updated to filter by both `product_id` and `product_ids`.
  - `POST /api/v1/retailer/stores`: verified supported in Django `retailer_stores_view`.
