# STOCKALI — Known Issues Register

**Severity Counts:** `0 CRITICAL` | `0 HIGH` | `4 MEDIUM` | `3 LOW`

| ID | Severity | Area | Description |
| --- | --- | --- | --- |
| KI-01 | `MEDIUM` | ML / Data | All ML demand forecasts (`F0`–`F3`) and retail metrics use synthetic data (`is_synthetic=True`, `[SYNTHETIC]`) and do not prove real-world business performance. |
| KI-02 | `MEDIUM` | Big Data | `stockali_spark` runs in single-container `local[2]` mode (`640m` driver memory), not a multi-node distributed cluster. |
| KI-03 | `MEDIUM` | Dependencies | `pnpm audit --prod` reports `4` transitive `next > postcss` advisories (`2 moderate`, `2 high`, `0 critical`); `python-jose` emits `utcnow()` deprecation warnings. |
| KI-04 | `MEDIUM` | Deployment | Public cloud deployment awaits owner VPS, domain DNS, and `.env.production` secrets. |
| KI-05 | `LOW` | Frontend Lint | `frontend/` lacks a non-interactive `.eslintrc.json`, causing `npm run lint` (`next lint`) to prompt interactively in non-TTY shells (TypeScript `tsc --noEmit` passes with `0` errors). |
| KI-06 | `LOW` | Auth UX | `POST /api/v1/customer/verify-contact` uses simulated demo OTP `123456` (no live SMS/SMTP gateway). |
| KI-07 | `LOW` | Performance | First cold gunicorn worker request takes `~1.7s–2.8s` before stabilizing at `7ms–73ms`. |
