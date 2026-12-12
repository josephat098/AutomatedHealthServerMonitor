#!/usr/bin/env bash
set -euo pipefail

# Automated database backup routine for PostgreSQL (Docker or local) and SQLite dev DB.
BACKUP_DIR="${BACKUP_DIR:-./backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"

mkdir -p "$BACKUP_DIR"

if docker ps --format '{{.Names}}' 2>/dev/null | grep -q '^monitor_postgres$'; then
    OUT_FILE="$BACKUP_DIR/postgres_backup_${TIMESTAMP}.sql.gz"
    POSTGRES_USER="${POSTGRES_USER:-postgres}"
    POSTGRES_DB="${POSTGRES_DB:-server_monitor_db}"
    echo "Backing up PostgreSQL container 'monitor_postgres' -> $OUT_FILE"
    docker exec monitor_postgres pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" | gzip > "$OUT_FILE"
elif [ -f "./server_monitor_dev.db" ]; then
    OUT_FILE="$BACKUP_DIR/sqlite_backup_${TIMESTAMP}.db"
    echo "Backing up SQLite database -> $OUT_FILE"
    cp "./server_monitor_dev.db" "$OUT_FILE"
else
    echo "No active monitor_postgres container or local server_monitor_dev.db found." >&2
    exit 1
fi

find "$BACKUP_DIR" -type f -mtime +"$RETENTION_DAYS" -delete 2>/dev/null || true
echo "Backup completed successfully."
