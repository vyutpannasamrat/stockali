# STOCKALI — API Parity Report

See [API_ENDPOINT_MAPPING.csv](file:///c:/Projects/stockali/docs/django-migration/API_ENDPOINT_MAPPING.csv) for the route-by-route disposition of all `138` FastAPI routes:
- **`MIGRATED_AND_VERIFIED`:** `54` routes across Health, Auth, Stores/GeoJSON, Products/Compare/Autocomplete, Inventory, Sales, Replenishment, Customer Portal, Retailer Portal, Admin Governance, Signals, Forecasts, GraphX, and Spark Observability.
- **`PENDING_ON_FASTAPI`:** `84` routes (including `/docs`, `/redoc`, `/openapi.json`, `/docs/oauth2-redirect`, plus secondary `/api/v1/ds/*`, `/api/v1/retailer/*`, `/api/v1/customer/*`, `/api/v1/graphs/*` sub-routes) still served on port `8000`.
