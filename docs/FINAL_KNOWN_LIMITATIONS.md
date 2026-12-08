# STOCKALI — Final Known Limitations & Honest Disclosures

1. **Synthetic Data Mode (`[SYNTHETIC]`):** Operational catalog, store inventory, sales history, and demand signals are synthetically generated for BTech Data Science research demonstration (`data_is_synthetic=True`). They validate methodology and engineering pipelines, not real-world commercial revenue lift.
2. **ML Cohort Findings (`n_series = 132`, `4` Fixed-Origin Folds):**
   - On the matched `n_series=132` (`23,768` panel rows, `random_seed=42`) evaluation, **`F0` LightGBM (`40.64%` WAPE, `0.7577` MASE)** outperforms `F0+` LightGBM (`42.70%` WAPE, `0.7829` MASE) and `F2` LightGBM (`42.70%` WAPE, `0.7833` MASE, `+0.003%` relative delta) on **inventory-censored observed sales**, because `oos_search` and `notify_me` reflect *unmet* demand when shelves are empty rather than realized sales.
3. **Single-Node Spark Execution:** Apache Spark `4.3.0` and Scala `2.13` GraphX run in `local[2]` single-node Docker mode (`640m` driver memory), not a multi-node YARN/Kubernetes cluster.
4. **Simulated OTP (`B2C-A-02`):** Contact verification returns `demo_otp: "123456"` because no paid Twilio/SMTP gateway is provisioned.
5. **Accepted `P3` Scope Exclusions (`10` items) & `N/A` (`1` item):**
   - `SUP-01` (Supplier portal — consolidated into `CustomRestockCategory`), `STK-03` (Flutter mobile app — responsive web UI provided), `STK-07` (Redis — omitted within RAM budget), `SHR-D-07` (external SMS/push), `B2C-F-11` (customer ratings/reviews), `B2B-K-03` (supplier delivery trends), `B2C-I-07`, `B2C-L-06`, `B2C-L-08`, `B2C-L-09`, `B2C-L-10`.
6. **External M5 Archive:** 3 M5 tests (`test_m5.py` × 2, `test_spark_m5_non_synthetic_isolation`) skip automatically unless `/data/raw/m5` is mounted.
7. **Frontend ESLint & QA Host Deps:** `pnpm run lint` (`next lint`) requires interactive `.eslintrc.json` setup (`eslint` is not installed); `qa/node_modules` is omitted on the host (Playwright/axe-core/Lighthouse run in the QA container).
8. **Remaining `17` `P2`/`P3` Partial Refinements:** Cross-device recent search sync (`B2C-B-13`), custom multi-column sort weights (`B2C-B-20`), empirical price-elasticity model (`ML-B-07`/`B2B-L-05`), automated periodic ML retraining cron (`BD-C-09`), and minor UI sub-charts (`B2B-J-07`, `B2B-K-02`, `B2B-K-08`, `B2B-O-14`, etc.).
