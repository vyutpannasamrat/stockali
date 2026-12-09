# Final Accessibility Report

Executed `qa/tests/a11y.spec.ts` (`@axe-core/playwright` WCAG 2.1 AA + horizontal overflow audit) against live `http://localhost:3000` (connected to Django `:8000`) after fixing mobile `<select>` overflow (`max-w-full min-w-0`) in `frontend/src/app/forecasts/page.tsx`:
- **Desktop (`1280x800`):** **PASS** (`1.0m`, 0 WCAG AA violations, no horizontal overflow)
- **Tablet (`768x1024`):** **PASS** (`26.1s`, 0 WCAG AA violations, no horizontal overflow)
- **Mobile (`375x812`):** **PASS** (`25.8s`, 0 WCAG AA violations, no horizontal overflow)
