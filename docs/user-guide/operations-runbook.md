# Operations & Handover Runbook

## 1. Production Deployment & HTTPS Hardening
1. Populate `.env` with production secrets (`SECRET_KEY`, `CREDENTIAL_ENCRYPTION_KEY`, PostgreSQL credentials, `FIRST_SUPERADMIN_PASSWORD`, and webhook tokens).
2. Set `APP_ENV=production`, `DEBUG=False`, `USE_POSTGRES=True`, `AUTO_CREATE_TABLES=False`, and `SSH_STRICT_HOST_KEY_CHECKING=True`.
3. Add verified remote server host fingerprints to `./secrets/known_hosts` (`ssh-keyscan -p <port> <host> >> ./secrets/known_hosts`).
4. Configure TLS certificates in `deployment/nginx/nginx.conf` (uncomment the port `443 ssl http2` block and mount `/etc/nginx/ssl`).
5. Launch the stack:
   ```bash
   docker compose up -d --build
   ```

## 2. Database Migrations (Alembic)
Always run schema migrations from `backend/` before starting a new release:
```bash
cd backend
alembic upgrade head
```
In Docker deployments, `backend.Dockerfile` runs `alembic upgrade head` automatically before starting Uvicorn.

## 3. Background Worker & Scheduler Operations
- In standalone local dev (`ENABLE_BACKGROUND_POLLER=True`), FastAPI runs an in-process asynchronous polling sweep every 15s respecting each server's `monitoring_interval`.
- In multi-container production (`ENABLE_BACKGROUND_POLLER=False` in `docker-compose.yml`), `celery_beat` dispatches `tasks.scheduler_poll_active_servers` every 60s to `celery_worker`.
- Inspect worker health:
  ```bash
  docker compose logs -f celery_worker celery_beat
  ```

## 4. Automated Backup & Restore Routine
Run the backup scripts manually or schedule via cron / Windows Task Scheduler:
- **Linux / macOS**:
  ```bash
  ./scripts/backup_db.sh
  ```
- **Windows PowerShell**:
  ```powershell
  .\scripts\backup_db.ps1 -BackupDir .\backups -RetentionDays 14
  ```
Restore PostgreSQL backup:
```bash
gunzip -c backups/postgres_backup_YYYYMMDDTHHMMSSZ.sql.gz | docker exec -i monitor_postgres psql -U postgres server_monitor_db
```

## 5. Security Controls & Verification
- **Credential Encryption at Rest**: SSH keys, passwords, and passphrases are encrypted with Fernet symmetric encryption (`CREDENTIAL_ENCRYPTION_KEY` or SHA-256 derived key from `SECRET_KEY`) and never serialized in API responses.
- **Read-Only Whitelisted SSH Execution**: `SecureSSHClient.execute_command` rejects any command outside `APPROVED_MONITORING_COMMANDS`.
- **RBAC & Audit Trail**: All mutations (`SERVER_*`, `USER_*`, `THRESHOLDS_*`, `ALERT_ACKNOWLEDGED`, `INCIDENT_*`, `AUTH_*`) are recorded in `audit_logs`.
- **Verification**:
  ```powershell
  .\backend\.venv\Scripts\python.exe -m pytest backend/tests -v
  cd frontend && npm.cmd run build
  ```
