# PHASE 0 — Risk Register

| Risk ID | Description | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| **RSK-01** | `pickup-request-v1` Apicurio schema rejects `pickup.<status>` events from `retailer.py` | High (Active) | High | Align `event_type` to `pickup.requested`/`pickup.unavailable` (WS-001) |
| **RSK-02** | Test suites mutating `stores`/`sales` cause GraphX/Spark reconciliation drift | High (Active) | Medium | Add `finally` cleanup in tests + refresh `batch_analytics.py` (WS-002) |
| **RSK-03** | Docker RAM limit (`3.718 GiB`) exceeded if extra services (Redis/cluster) are added | Medium | High | Strictly prohibit Redis/multi-node Spark; stay within `~2.02 GiB` |
| **RSK-04** | Misrepresenting synthetic `F2`/`F3` ML results as outperforming `F0+` | Low | High | Preserve negative findings honestly (`F0+` beats `F2`/`F3` on current seed) |
| **RSK-05** | Frontend regressions undetected due to only 2 Vitest smoke tests | Medium | Medium | Add Playwright E2E suite in Phase 7 (WS-004) |
