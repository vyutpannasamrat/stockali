# STOCKALI — Target Django Architecture

- **Frontend:** Next.js 15 + React 19 + TypeScript (preserved without UI rewrite; switches `NEXT_PUBLIC_API_URL` at cutover).
- **Backend:** Django `5.1.4` + Django REST Framework `3.15.2` + GeoDjango (`django.contrib.gis`) + `gunicorn`.
- **Database:** PostgreSQL `16.9` + PostGIS `3.5` (`40` operational tables adopted non-destructively via `managed = False` during parallel migration).
- **Cache & Async:** `redis:7.4-alpine` + `celery==5.4.0` + Celery Beat schedule for `expire_stale_pickups_task` and `generate_scheduled_notifications_task`.
- **Data Science & Big Data:** Preserves `app/ml/` (`LightGBM`, `XGBoost`, `Croston`, `SBA`), Kafka + Apicurio, MinIO Bronze/Silver/Gold, Spark `4.3.0` (`local[2]`), and Scala `2.13` GraphX.
