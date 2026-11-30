#!/usr/bin/env bash
set -euo pipefail

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/stockali_${TIMESTAMP}.dump"

mkdir -p "${BACKUP_DIR}"
echo "Creating PostgreSQL backup at ${OUT_FILE}..."
docker compose -f "${COMPOSE_FILE}" exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "${OUT_FILE}"
ls -lh "${OUT_FILE}"
echo "Backup completed."
