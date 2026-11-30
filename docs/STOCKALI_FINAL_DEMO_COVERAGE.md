# STOCKALI — Final Demonstration Coverage Checklist (Presentation Order)

**Pre-Demo Setup Checklist:**
1. Confirm `docker compose ps` shows `db`, `backend`, `frontend` healthy (plus `minio`, `kafka`, `apicurio`, `spark` if demonstrating live Big Data triggers).
2. Confirm `http://localhost:3000` loads cleanly and `.env` has `SEED_DEMO_PASSWORD` set for `customer1`, `retailer1`, `admin1`.
3. Do **not** claim: live payment gateway, live SMS/OTP delivery (`demo_otp: "123456"`), Flutter mobile app, Redis caching, multi-node Spark cluster, or real-world commercial revenue lift.

---

## 1. Customer Journey (Light Operational Mode)
| Step | Feature | Route | Role | Actions & Expected Result | Evidence |
|---|---|---|---|---|---|
| 1.1 | Sign In & Localization | `/login`, `/marketplace` | `customer1` | Sign in; switch EN → TE/HI/PA in header; verify immediate translation | `test_api.py`, `i18n_parity.test.tsx` |
| 1.2 | PostGIS Store Discovery | `/map` | `customer1` | Select Bengaluru/Hyderabad preset; adjust `2–25 km` radius slider; filter by `Kirana` | `test_india_ecosystem.py` |
| 1.3 | Product Search & Compare | `/marketplace` → `/products/[id]` | `customer1` | Search `"Rice"`; open product; compare nearby store prices, stock status, `[SYNTHETIC]` label, and distance | `test_v3_complete_platform.py` |
| 1.4 | Out-of-Stock Notify-Me | `/products/[id]`, `/account` | `customer1` | Click **Notify Me** on an OOS store listing; verify subscription in `/account` | `test_v3_complete_platform.py` |
| 1.5 | Shopping List & Pickup | `/shopping-lists` | `customer1` | Add items, edit qty, add shopkeeper note, **Submit to Store**; view **Pickup Orders** tab (`Pay at Store` notice) | `test_security_acceptance.py` |

---

## 2. Retailer Operations (Light Operational Mode)
| Step | Feature | Route | Role | Actions & Expected Result | Evidence |
|---|---|---|---|---|---|
| 2.1 | Dashboard & Simple Mode | `/dashboard` | `retailer1` | Show Pending Pickups, Low Stock, Recent Sales, 7-Day Revenue; toggle **Simple Mode** | `test_api.py`, Browser check |
| 2.2 | Pickup Desk & Reservation | `/retailer/operations?tab=pickups` | `retailer1` | Accept submitted pickup (or propose substitution) → `ready` → `collected`; verify atomic `reserved_stock` & `current_stock` update | `test_security_acceptance.py` |
| 2.3 | Inventory & Quick Sale | `/inventory` | `retailer1` | Adjust stock with reason; record Quick Sale (`1` unit) demonstrating `FOR UPDATE` locking | `test_phase_a_remediation.py` |
| 2.4 | Batches, Pricing & Rules | `/retailer/operations` | `retailer1` | Switch lazily across `Expiry & Batches` (FEFO), `Pricing & Discounts`, `Restock Rules` | `test_v3_complete_platform.py`, Browser check |
| 2.5 | Replenishment Engine | `/replenishment` | `retailer1` | Show stockout risk, suggested reorder qty, and explicit `unavailable` status when no forecast exists | `test_phase_a_remediation.py` |

---

## 3. Intelligence Mode & F0–F3 Research (Dark Mode)
| Step | Feature | Route | Role | Actions & Expected Result | Evidence |
|---|---|---|---|---|---|
| 3.1 | Demand Signals | `/signals` | `retailer1` | Show `INTELLIGENCE MODE` badge, `F1`/`F2`/`F3` totals, and 30-day trend chart | Browser check, `test_api.py` |
| 3.2 | Forecasting | `/forecasts` | `retailer1` | Select store + product; compare `Observed Sales` vs `7-Day Forecast` across `F0`–`F3` (`±1.645σ` residual band) | `test_forecasters.py`, Browser check |
| 3.3 | F2 vs F0+ Research | `/research` | `retailer1` / `admin1` | Show non-dismissible `Research Integrity Notice`, 4-fold fixed-origin CV, WAPE, per-series MASE, 95% block bootstrap CIs; explain censored-sales `F0` vs `F2` honestly | `test_evaluation.py`, `test_phase_c_remediation.py` |

---

## 4. Big Data, GraphX & Admin Governance
| Step | Feature | Route | Role | Actions & Expected Result | Evidence |
|---|---|---|---|---|---|
| 4.1 | Command Center | `/dashboard/command-center` | `admin1` | Show ABC-XYZ matrix, Kafka + Apicurio (`6` schemas), MinIO Medallion, and exact Spark `local[2]` reconciliation (`392,274` rows, `1,415,601` units, `0.0` drift) | `test_spark_phase2.py`, `test_streaming_lakehouse.py` |
| 4.2 | GraphX Explorer | `/dashboard/graph-explorer` | `admin1` | Switch between `Store–Product`, `Product Association`, and `Customer Interest` (`277,398` V, `499,411` E, sampled Cytoscape view) | `test_graphx_phase3.py`, Browser check |
| 4.3 | Admin Governance | `/admin` | `admin1` | Show retailer verification approval, store suspension (`ConfirmDialog`), stale inventory/duplicates, and immutable `AuditLog` | `test_security_acceptance.py` |
