# Phase 4 Known Issues & Rollback Notes

1. **Default Dev Container Still Targets FastAPI (`:8000`):**
   - Per Phase 4 rules, `stockali_frontend` (`:3000`) and `stockali_backend` (`:8000`) remain unchanged as the rollback baseline until final cutover approval. Switching `.env` `NEXT_PUBLIC_API_URL` from `http://localhost:8000` to `http://localhost:8002` completes the cutover.
2. **QA Seed-Specific Suite (`e2e_full_journey.spec.ts`):**
   - `qa/tests/e2e_full_journey.spec.ts` targets the isolated QA database users (`team_customer_1`, `team_retailer_1`), whereas `qa/tests/e2e_django_cutover.spec.ts` was added to exercise the live seeded demo accounts (`customer1`, `retailer1`, `admin1`) against Django `:8002`.
3. **CORS Origins in Production:**
   - `DEBUG=True` now auto-includes `http://localhost:3001` and `http://localhost:3002`. In production (`ENVIRONMENT=production`), `CORS_ORIGINS` must explicitly list all allowed frontend origins.
