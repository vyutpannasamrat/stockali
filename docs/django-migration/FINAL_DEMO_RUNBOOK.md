# Final STOCKALI Demo Runbook

## Demo Accounts (Seeded in `stockali` DB)
- **Customer:** `customer1` / `stockali123` → `/marketplace`, `/map`, `/shopping-lists`, `/account`
- **Retailer:** `retailer1` / `stockali123` → `/inventory`, `/replenishment`, `/forecasts`, `/signals`, `/research`, `/dashboard/graph-explorer`
- **Admin:** `admin1` / `stockali123` → `/admin` and Django Admin (`http://localhost:8002/django-admin/`)

## Live Endpoints
- Frontend UI: `http://localhost:3000`
- Django API & Health: `http://localhost:8002/api/v1/health`
- MinIO Console: `http://localhost:9001`
- Apicurio Registry: `http://localhost:8081`

## Quick Smoke Verification
```powershell
docker compose ps
docker compose exec -T django_backend pytest -v
docker compose exec -T frontend npm test
```
