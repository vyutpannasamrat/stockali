# STOCKALI — QA Accessibility & Responsiveness Report

**Tool:** `@axe-core/playwright` (`wcag2a`, `wcag2aa`) via [a11y.spec.ts](file:///c:/Projects/stockali/qa/tests/a11y.spec.ts)  
**Scope:** `10` routes × `3` viewports (`desktop 1280x800`, `tablet 768x1024`, `mobile 375x812`) = **`30` checks**.

## Summary
- **Horizontal Overflow (`scrollWidth > clientWidth + 2`):** **`0 / 30`** (All 10 routes fit cleanly on desktop, tablet, and mobile).
- **Critical WCAG Violations:** **`0 / 30`** (Fixed unassociated `<label>`s on `/login` and missing `aria-label`s on `/shopping-lists` and `/inventory`).
- **Serious WCAG Violations:** **`5`** total across `30` checks:
  1. `/forecasts` (`desktop`, `tablet`, `mobile`): `1` node `color-contrast` (serious).
  2. `/inventory` (`tablet`, `mobile`): `1` node `scrollable-region-focusable` (serious — horizontal table wrapper lacks `tabIndex={0}`).
- **All Clean (`0` violations across all 3 viewports):** `/login`, `/marketplace`, `/map`, `/shopping-lists`, `/account`, `/dashboard`, `/retailer/operations`, `/admin`.
