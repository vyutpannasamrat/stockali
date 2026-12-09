# STOCKALI — Performance Optimization Plan

## Measured Baseline
- Warm API latency (`CaptureQueriesContext`): `/products` `7.3ms` (`1` query), `/inventory/{id}` `12.12ms` (`4` queries), `/forecasts/compare` `16.3ms` (`1` query), `/stores` PostGIS `73.32ms` (`2` queries).
- `DB_CONN_MAX_AGE=60` and `CONN_HEALTH_CHECKS=True` already enabled.

## Dependency-Ordered Optimization Plan
1. **P1 — Gunicorn `--preload`:** Add `--preload` to `backend_django/Dockerfile` CMD so workers share imported pandas/GeoDjango modules and eliminate `~1.7s–2.8s` cold first-hit latency.
2. **P2 — Redis Cache for Read-Heavy Catalog/Compare:** Cache `/api/v1/products/categories`, `/api/v1/forecasts/compare`, and `/api/v1/signals/summary` in Redis (`ttl=60s`) with cache invalidation on updates.
3. **P2 — Spark Scaling:** Move `stockali_spark` from `local[2]` (`640m`) to external Spark standalone/YARN cluster when event volume exceeds `1M+` rows/day.
4. **P3 — Next.js Production Build (`Dockerfile.prod`):** Always serve `next start` (`NODE_ENV=production`) rather than `pnpm dev` in staging/production to minimize frontend memory (`1.293GiB` in dev) and LCP.
