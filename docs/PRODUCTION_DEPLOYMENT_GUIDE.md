# STOCKALI — Production Deployment & Custom Domain Guide

This guide prepares STOCKALI (`C:/Projects/stockali`, branch `remediation-master`) for public HTTPS deployment behind a custom domain for **seven concurrent team members** without requiring any member to run localhost, Docker, or a local database.

---

## 1. Recommended Hosting Architecture
Deploy on a single Linux VPS (Ubuntu 24.04 LTS) running Docker Compose (`docker-compose.prod.yml`):
- **Public Edge (`caddy`, ports `80`/`443` only):** Terminates TLS (automatic Let's Encrypt certificates + HTTP→HTTPS redirect), applies security headers (`HSTS`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), routes `/api/*` to `backend:8000`, and routes `/*` to `frontend:3000`.
- **Private Application Network (`stockali_internal`):**
  - `frontend` (Next.js 15 production build via `frontend/Dockerfile.prod`) — **no public port**.
  - `backend` (FastAPI + Uvicorn 2 workers via `backend/Dockerfile.prod`, non-root `appuser`, `/docs` disabled in production) — **no public port**.
  - `db` (PostgreSQL 16 + PostGIS 3.5 with persistent `postgres_data` volume) — **no public port**.
- **Optional On-Demand Big Data Services (Private Profiles):**
  - `minio` (`--profile lakehouse`), `kafka` + `apicurio` (`--profile streaming`), `spark` (`--profile spark`, `local[2]` single-node mode). None are publicly exposed. Start them only when running lakehouse/streaming/Spark/GraphX batch jobs unless permanent streaming is required.

---

## 2. Hosting Provider Requirements
- **Core Operational + ML Hosting (always-on `caddy` + `frontend` + `backend` + `db`):**
  - **2 vCPU, 4 GiB RAM, 40 GiB SSD** minimum (handles 7 concurrent users comfortably).
- **Full Stack with Permanent Kafka + MinIO + Spark/GraphX:**
  - **4 vCPU, 8 GiB RAM, 60 GiB SSD** minimum (`spark` alone requires up to `1.25 GiB`, `kafka` `640 MiB`, `minio` `384 MiB`, `apicurio` `384 MiB`).
- **Firewall (UFW / Cloud Security Group):** Allow **only** TCP `22` (SSH, key-only), `80` (HTTP→HTTPS redirect), and `443` (HTTPS). Block `5432`, `8000`, `3000`, `9000`, `9001`, `9092`, `8081`.

---

## 3. Domain Purchasing and DNS Steps
1. Purchase a custom domain from any registrar (e.g., Cloudflare, Namecheap, Porkbun, GoDaddy).
2. Create DNS records pointing to your VPS public IPv4 address (`<SERVER_IP>`):
   - **A Record:** `app` (or `@` for apex) → `<SERVER_IP>` (TTL Auto/300s).
   - **CNAME Record (optional `www`):** `www` → `app.<your-domain>` (if serving apex + `www`).
3. Verify DNS propagation before starting Caddy: `dig +short app.<your-domain>`.
4. Ensure any CDN proxy (e.g., Cloudflare orange cloud) is set to **DNS-only** during initial Let's Encrypt issuance or **Full (Strict)** afterward.

---

## 4. Environment Configuration
1. Copy `.env.production.example` to `.env.production` on the server (**never** commit `.env.production` to Git):
   ```bash
   cp .env.production.example .env.production
   chmod 600 .env.production
   ```
2. Set real domain and strong generated secrets:
   - `APP_DOMAIN=<your-custom-domain>`
   - `NEXT_PUBLIC_API_URL=https://<your-custom-domain>`
   - `CORS_ORIGINS=https://<your-custom-domain>`
   - `SECRET_KEY=$(openssl rand -hex 32)`
   - `POSTGRES_PASSWORD`, `MINIO_ROOT_PASSWORD`, `TEAM_DEFAULT_PASSWORD` (strong ≥16-char values).
3. Verify: `ENVIRONMENT=production`, no `localhost` URLs, no `*` in `CORS_ORIGINS`, `DATA_IS_SYNTHETIC=true` if demonstrating synthetic research data.

---

## 5. Database Deployment
1. Start PostgreSQL/PostGIS and apply Alembic migrations (`0001` → `0010`):
   ```bash
   docker compose -f docker-compose.prod.yml up -d db
   docker compose -f docker-compose.prod.yml run --rm backend alembic upgrade head
   docker compose -f docker-compose.prod.yml run --rm backend alembic current
   ```
2. Seed baseline data (if fresh database):
   ```bash
   docker compose -f docker-compose.prod.yml run --rm backend python -m app.seed_v3
   docker compose -f docker-compose.prod.yml run --rm backend python -m app.data.india_ecosystem --scale large --seed 42
   ```
   *Note: Never re-run destructive resets on an active database; `india_ecosystem` uses deterministic UUIDs (`seed=42`).*

---

## 6. Application Deployment
Build and start the core production stack:
```bash
docker compose -f docker-compose.prod.yml up -d --build caddy frontend backend db
docker compose -f docker-compose.prod.yml ps
```
Verify `/api/v1/health` inside `backend` and `https://<your-custom-domain>/api/v1/health` externally.

---

## 7. HTTPS Setup
- `deploy/Caddyfile` automatically provisions and renews TLS certificates from Let's Encrypt for `{$APP_DOMAIN}` and redirects `http://` → `https://`.
- Certificate state persists in the `caddy_data` Docker volume so container restarts do not trigger rate limits.

---

## 8. Seven-Member Account Provisioning
Provision 7 separate, role-scoped accounts (`1` `admin`, `3` `retailer`s with isolated stores, `3` `customer`s) using `backend/app/scripts/provision_team.py`:
```bash
docker compose -f docker-compose.prod.yml exec -T backend python -m app.scripts.provision_team
```
- Each team member signs in with their own credentials (`team_admin_1`, `team_retailer_1..3`, `team_customer_1..3`).
- To deactivate or reactivate a member:
  ```bash
  docker compose -f docker-compose.prod.yml exec -T backend python -m app.scripts.provision_team --deactivate team_customer_3
  docker compose -f docker-compose.prod.yml exec -T backend python -m app.scripts.provision_team --activate team_customer_3
  ```
- **Manual step:** Share individual initial credentials securely out-of-band; instruct members to keep accounts separate (no shared admin login).

---

## 9. Backup and Restoration
- **Automated Daily Backup (cron on host at 02:00 UTC):**
  ```cron
  0 2 * * * cd /opt/stockali && COMPOSE_FILE=docker-compose.prod.yml bash scripts/backup_db.sh >> /var/log/stockali_backup.log 2>&1
  ```
- **Manual Backup & Restore:**
  ```bash
  COMPOSE_FILE=docker-compose.prod.yml bash scripts/backup_db.sh
  COMPOSE_FILE=docker-compose.prod.yml bash scripts/restore_db.sh ./backups/stockali_<timestamp>.dump
  ```

---

## 10. Updating the Application
1. Run CI/regression tests before pulling to production.
2. Create a pre-update backup (`scripts/backup_db.sh`).
3. Pull release tag/commit, run `alembic upgrade head`, and rebuild `backend` + `frontend`:
   ```bash
   git pull origin remediation-master
   docker compose -f docker-compose.prod.yml build backend frontend
   docker compose -f docker-compose.prod.yml run --rm backend alembic upgrade head
   docker compose -f docker-compose.prod.yml up -d backend frontend caddy
   ```

---

## 11. Troubleshooting
- **502 Bad Gateway from Caddy:** Check `docker compose -f docker-compose.prod.yml logs backend frontend` and container health (`ps`).
- **CORS Blocked in Browser:** Confirm `CORS_ORIGINS` and `NEXT_PUBLIC_API_URL` in `.env.production` match `https://<your-custom-domain>` exactly (no trailing slash).
- **Certificate Issuance Failed:** Confirm ports `80` and `443` are open in the cloud firewall and DNS `A` record points to `<SERVER_IP>`.
- **Startup Crash (`SECRET_KEY` / `SQLite` / `*` CORS):** Production `lifespan` intentionally fails fast if placeholder `SECRET_KEY`, SQLite `DATABASE_URL`, or wildcard `*` CORS is configured.

---

## 12. Rollback Procedure
1. Check out the previous known-good Git commit/tag: `git checkout <prev-tag>`.
2. If a schema migration occurred, restore the pre-upgrade dump (`scripts/restore_db.sh ./backups/stockali_<pre_upgrade>.dump`) or run `alembic downgrade -1`.
3. Rebuild and restart: `docker compose -f docker-compose.prod.yml up -d --build backend frontend`.

---

## 13. Estimated Monthly Operating Costs (Assumptions Stated)
- **Option A — Core App + ML (`2 vCPU / 4 GiB RAM / 40 GiB SSD` VPS, on-demand Spark):**
  - VPS (Hetzner CX22 / DigitalOcean / Linode / AWS Lightsail): **~$6–$24 / month**
  - Custom Domain (`.com` / `.in` / `.dev` amortized): **~$1–$2 / month** (~$10–$18/year)
  - Let's Encrypt TLS (via Caddy): **$0 / month**
  - **Total Option A:** **~$7–$26 / month**
- **Option B — Full Permanent Big Data Stack (`4 vCPU / 8 GiB RAM / 80 GiB SSD` VPS):**
  - VPS: **~$16–$48 / month** + Domain **~$1–$2 / month** → **~$17–$50 / month**
- *Assumptions:* Single-region VPS, 7 team members (low bandwidth), self-hosted PostgreSQL/PostGIS & MinIO volumes on VPS SSD (no managed RDS/EKS fees).

---

## Production Readiness Checklist
- [ ] Custom domain purchased and `A`/`CNAME` DNS records resolve to server IP.
- [ ] `.env.production` created from `.env.production.example` with unique generated secrets (`chmod 600`).
- [ ] Firewall restricts inbound traffic to `22`, `80`, `443` only (`5432`, `8000`, `3000`, `9000`, `9092` blocked).
- [ ] `docker compose -f docker-compose.prod.yml up -d --build` healthy across `caddy`, `frontend`, `backend`, `db`.
- [ ] `alembic current` reports `0010 (head)`.
- [ ] All 7 team accounts provisioned (`provision_team.py`) and verified over HTTPS.
- [ ] `scripts/backup_db.sh` cron scheduled and `scripts/restore_db.sh` verified.
