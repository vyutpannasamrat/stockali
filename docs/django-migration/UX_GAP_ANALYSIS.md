# STOCKALI — UX Gap Analysis

## Strengths Verified
- Dual-Layer theme consistency (Operational Light `#f8fafc`/`#2563eb`/`#059669` vs Intelligence Dark `#020617`/`#06b6d4`).
- `EN` / `TE` / `HI` / `PA` localization parity (`4/4` Vitest).
- `3/3` Playwright `a11y.spec.ts` passes across desktop (`1280x800`), tablet (`768x1024`), and mobile (`375x812`).

## Remaining UX Gaps
1. **[MEDIUM] Demo OTP UX (`B2C-A-02`):** `/account` contact verification accepts simulated OTP `123456` without real SMS/email delivery.
2. **[LOW] Client-Only Recent Searches (`B2C-B-13`):** Stored in `localStorage`, not synced across devices via `CustomerProfile`.
3. **[LOW] Batch Clearance & Price Scenario UI (`B2B-E-12`, `B2B-L-05`):** Backend data exists, but dedicated interactive scenario sliders/clearance progress bars on `/retailer/operations` are partial.
4. **[LOW] Non-TTY ESLint Config:** Add `.eslintrc.json` for automated CI lint checks.
