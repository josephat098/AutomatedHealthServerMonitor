# User Manual & Getting Started Guide

## 1. Prerequisites
- Python 3.11+
- Node.js 18+ and npm
- Git
- Docker & Docker Compose (optional, for containerized PostgreSQL + Redis + Celery + Nginx production deployment)

## 2. Cryptographic & Environment Setup
1. Copy the template environment file:
   ```bash
   cp .env.example .env
   ```
2. Generate a production JWT `SECRET_KEY` and test SSH keypair:
   ```bash
   python scripts/generate_keys.py
   ```
3. Update `.env` with your generated `SECRET_KEY` and optional `CREDENTIAL_ENCRYPTION_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_DEFAULT_CHAT_ID`, and `DISCORD_WEBHOOK_URL`.

## 3. Standalone Local Development (SQLite / PostgreSQL)
### Backend Initialization
```bash
cd backend
python -m venv .venv

# Windows:
.\.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
API Documentation will be live at `http://localhost:8000/docs`.

### Frontend Initialization
```bash
cd frontend
npm install
npm run dev
```
Web Dashboard will be live at `http://localhost:5173`.

## 4. Containerized Production Deployment (Docker Compose)
```bash
docker compose up -d --build
```
Services started:
- `postgres` (PostgreSQL 16)
- `redis` (Redis 7 broker & result backend)
- `backend` (FastAPI + Alembic automatic `upgrade head`)
- `celery_worker` & `celery_beat` (automated SSH polling every 60s)
- `frontend` (Nginx serving React build + `/api` REST & WebSocket reverse proxy on port 80)
- `demo_linux_server` (isolated Ubuntu SSH target node on port 2222 for lab testing)

## 5. Default Super Administrator Credentials
- **Username**: `superadmin`
- **Password**: `AdminSecurePassword123!`
- **Email**: `admin@servermonitor.local`

*Always change default credentials via Settings -> Change Account Password immediately after first production deployment.*
