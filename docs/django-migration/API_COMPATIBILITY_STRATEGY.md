# STOCKALI — API Compatibility Strategy

- All migrated Django endpoints preserve exact FastAPI `/api/v1/...` paths, HTTP methods, status codes (`200`, `201`, `400`, `401`, `403`, `404`, `409`, `422`), and JSON response keys.
- `StockaliJWTAuthentication` decodes FastAPI `HS256` tokens (`iss=stockali-api`, `aud=stockali-client`) and verifies `$sha256-bcrypt$` password hashes identically, allowing zero-downtime token interoperability between `:8000` (FastAPI) and `:8002` (Django).
