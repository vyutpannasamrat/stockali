# STOCKALI — Frontend Performance & 21st.dev Component Integration Standards

## 1. Purpose
This document defines the mandatory engineering standards for integrating future UI components (including components adapted from **21st.dev**) into STOCKALI without degrading bundle size, hydration speed, runtime smoothness, accessibility, localization, or Dual-Layer theme integrity.

---

## 2. Core Architecture Constraints
1. **Stack Reuse:** Use existing Next.js 15 (App Router), React 19, TypeScript 5.7, Tailwind CSS 3.4, `lucide-react`, `recharts`, and `cytoscape`.
2. **No Duplicate Libraries:** Do **not** install competing UI kits (MUI, AntD, Chakra), competing icon packs, or heavy animation libraries (`framer-motion`, `gsap`, `lottie-web`) when CSS transitions or Tailwind utilities suffice.
3. **Dual-Layer Theme Parity:**
   - **Operational Mode (Light):** Crisp slate/white surfaces (`bg-slate-50`, `bg-white`, `text-slate-900`) for Customer, Retailer operational, and Admin routes.
   - **Intelligence Mode (Dark):** Deep navy/slate surfaces with cyan accents (`INTEL_SURFACE`, `INTEL_CHART` from `@/lib/theme`) for `/forecasts`, `/signals`, `/research`, `/dashboard/command-center`, and `/dashboard/graph-explorer`.
   - Never hardcode light-only or dark-only colors inside shared components; accept a `dark?: boolean` prop or read CSS tokens from `globals.css`.
4. **4-Language Localization:** Every user-visible string (headings, labels, empty states, tooltips, ARIA labels) must use `useI18n()` (`t("...")`) and maintain parity across **EN, TE, HI, and PA** in `frontend/src/lib/i18n.tsx`.
5. **RBAC & Synthetic Provenance:** Never bypass `AppShell` role visibility or strip `[SYNTHETIC]` / `ResearchDisclaimer` notices from ML/demand views.

---

## 3. Evaluating a 21st.dev Component Before Import
Before copying or installing any component from 21st.dev:
1. **Inspect `package.json` dependencies:** Reject components requiring `framer-motion`, `@radix-ui/*` cascades, or Three.js unless a clear, irreplaceable functional need is approved.
2. **Check Client vs. Server boundary:** Keep `"use client"` strictly on interactive leaf components; never mark an entire page or layout `"use client"` just to host a decorative widget.
3. **Inspect CSS & GPU cost:**
   - Prefer `transform` and `opacity` transitions over `width`, `height`, `top`, `left`, or `box-shadow` animations.
   - Avoid continuous `backdrop-blur-*` on large scrolling containers or stacked cards.
   - Respect `@media (prefers-reduced-motion: reduce)` (already configured globally in `frontend/src/app/globals.css`).
4. **Inspect DOM footprint:** Ensure tables/lists paginate or cap DOM nodes (`<= 200` visible rows by default).

---

## 4. Lazy Loading & Bundle Hygiene
- **Never import heavy libraries globally** in `app/layout.tsx` or `AppShell.tsx`.
- **Dynamic imports for heavy widgets:** Any component importing `recharts`, `cytoscape`, `leaflet`, or rich editors **must** be loaded via `next/dynamic(..., { ssr: false, loading: () => <Skeleton /> })` or dynamic `await import(...)` inside `useEffect`.
- **Route loading boundaries:** Every heavy route must provide a `loading.tsx` skeleton matching its Operational (light) or Intelligence (`IntelligenceRouteSkeleton`) layout to keep CLS `<= 0.1`.

---

## 5. Adapting Styling, Mobile & Accessibility
- **Colors & Typography:** Map 21st.dev component classes to Tailwind tokens (`bg-background`, `text-foreground`, `border-border`, or `INTEL_SURFACE` in dark routes) and `font-sans`.
- **Touch Targets & Mobile:** All interactive buttons, tabs, and inputs must preserve `min-h-[44px]` touch targets and responsive `grid-cols-1 sm:grid-cols-2 lg:grid-cols-4` breakpoints (`375px`, `768px`, `1280px+`).
- **Keyboard & ARIA:** Preserve semantic `<button>`, `<label>`, `aria-label`, visible `:focus-visible` outlines, and `Escape` / focus return on dialogs (`ConfirmDialog`).

---

## 6. Component Performance Review Checklist
Before committing any newly integrated component:
- [ ] Zero new npm dependencies added (or explicitly justified & approved).
- [ ] `"use client"` pushed down to the smallest interactive boundary.
- [ ] Heavy charting/graphing dependencies loaded via `next/dynamic` or async `import()`.
- [ ] No API calls fired for inactive tabs (`tab`-scoped lazy loading).
- [ ] Supports both Operational (light) and Intelligence (dark) themes if shared.
- [ ] All strings translated in EN, TE, HI, and PA (`vitest` i18n parity passes).
- [ ] Mobile (`375px`), tablet (`768px`), and desktop (`1280px`) layouts verified without horizontal overflow.
- [ ] `prefers-reduced-motion` respected; no continuous blur/layout animations.
- [ ] `npx tsc --noEmit`, `npx vitest run`, and `npx next build` pass without bundle bloat.
