# Final Test Execution Report

| Suite | Environment | Command | Result |
| --- | --- | --- | --- |
| Django Full Suite (`pytest`) | `stockali_django_backend` (`:8000`) | `docker compose exec -T django_backend pytest -v` | **24 passed, 0 failed** (`31.77s`) |
| Django Deployment Security Check | `ENVIRONMENT=production` | `python manage.py check --deploy` | **0 issues** |
| Frontend TypeScript Check | `stockali_frontend` | `docker compose exec -T frontend npx tsc --noEmit` | **0 errors** (exit `0`) |
| Frontend Unit & Component (`Vitest`) | `stockali_frontend` | `docker compose exec -T frontend npm test` | **4 files / 16 passed** (`14.48s`) |
| Playwright E2E (`e2e_django_cutover.spec.ts`) | `http://localhost:3000` → `:8000` | `npx playwright test tests/e2e_django_cutover.spec.ts` | **5 passed, 0 failed** (`28.9s`) |
| Playwright Accessibility (`a11y.spec.ts`) | `http://localhost:3000` → `:8000` | `npx playwright test tests/a11y.spec.ts` | **3 passed, 0 failed** (desktop, tablet, mobile) |
