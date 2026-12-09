# Stage 16 Remaining Issues & Disclosures

1. **`eslint` DevDependency Missing (`LOW`):** `frontend/.eslintrc.json` was added, but `eslint` is not installed in `frontend/package.json` `devDependencies` (deferred to avoid altering locked pnpm dependencies).
2. **Simulated Contact OTP (`B2C-A-02`, `P1/P2`):** Remains demo OTP `123456` until live SMS/SMTP provider credentials are configured.
3. **Synthetic ML Baseline (`[SYNTHETIC]`):** Real-world store pilot (`PILOT_LAUNCH_PLAN.md`) required to replace synthetic sales/forecasts with observed POS telemetry.
4. **Cloud VPS/DNS & Exporters:** Awaits owner VPS/domain credentials (`PRODUCTION_DEPLOYMENT_GUIDE.md`).
