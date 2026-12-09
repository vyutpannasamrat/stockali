# STOCKALI — Final Product Completion Roadmap (Updated Post-Stage 16)

| Order | Phase | Status | Notes |
| --- | --- | --- | --- |
| **1** | **Pre-Pilot Hardening** | **COMPLETED (Stage 16)** | Gunicorn `--preload`, scoped `login` throttle (`10/min` prod), `.eslintrc.json` added (`PyJWT` migration optional) |
| **2** | **Core Commercial Features (`SUP-01`, `B2C-B-13`, `B2B-L-05`)** | **COMPLETED (Stage 16)** | Supplier Order Portal (`/supplier`), server-synced recent searches, price scenarios (`27/27` pytest) |
| **3** | **Pilot Infrastructure** | **PENDING OWNER VPS/DNS** | Provision VPS + DNS, `.env.production` secrets, deploy `docker-compose.django.prod.yml`, cron `pg_dump` |
| **4** | **Real-World Store Pilot** | **PENDING PILOT LAUNCH** | Onboard 15–25 stores, replace `[SYNTHETIC]` data with live POS/pickup telemetry, wire live SMS/SMTP OTP |
| **5** | **Scale & Enterprise** | **FUTURE ROADMAP** | Redis catalog caching, persistent Apicurio DB store, multi-node Spark cluster, automated retraining UI |
