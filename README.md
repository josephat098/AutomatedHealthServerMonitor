# Automated Remote Server Health Monitor

![System Architecture](https://img.shields.io/badge/Architecture-Monorepo-blue.svg)
![Python](https://img.shields.io/badge/Backend-FastAPI%20%7C%20SQLAlchemy%20%7C%20Paramiko-green.svg)
![React](https://img.shields.io/badge/Frontend-React%20%7C%20TypeScript%20%7C%20TailwindCSS-cyan.svg)
![Tests](https://img.shields.io/badge/Tests-Passing%20100%25-brightgreen.svg)

A centralized, enterprise-grade, agentless web platform that allows authorized administrators to monitor multiple remote Linux servers through secure SSH connections. Automatically collects server health metrics, stores and visualizes telemetry, detects abnormal conditions, and dispatches instant notifications to Telegram and Discord.

---

## 1. System Architecture & Workflow

```mermaid
flowchart LR
    Admin[Administrator] --> WebUI[Web Dashboard]
    WebUI -->|REST & WebSocket| BackendAPI[Backend FastAPI]
    BackendAPI --> MonitoringEngine[Monitoring Engine]
    MonitoringEngine -->|Whitelisted SSH| RemoteServers[Remote Linux Servers]
    RemoteServers --> Metrics[Metrics Collection]
    Metrics --> Database[(PostgreSQL / SQLite DB)]
    Database --> LiveDashboard[Real-time Dashboard]
    Metrics --> AlertEngine[Alert & Cooldown Engine]
    AlertEngine --> Webhooks[Telegram / Discord]
```

---

## 2. Monorepo Folder Structure

```
automated-server-monitor/
├── frontend/
│   ├── src/
│   │   ├── components/          # Reusable UI widgets (Navbar, Sidebar, StatCard, StatusBadge)
│   │   ├── contexts/            # React AuthContext with RBAC permissions & token refresh
│   │   ├── hooks/               # Custom hooks (useWebSocket for live telemetry stream)
│   │   ├── layouts/             # MainLayout wrapper
│   │   ├── pages/               # Dashboard, Servers, AddServer, ServerDetails, Monitoring, Alerts, Incidents, Reports, Notifications, Users, Settings, Login
│   │   ├── services/            # Axios API client with automatic JWT refresh rotation
│   │   ├── types/               # TypeScript interfaces and telemetry models
│   │   ├── utils/               # Formatting and conversion utilities
│   │   ├── App.tsx              # Central React Router navigation table
│   │   └── main.tsx             # Application DOM entry point
│   ├── package.json             # NPM dependencies (React, Recharts, Lucide, Axios, Tailwind)
│   └── vite.config.ts           # Vite build and REST/WebSocket proxy settings
├── backend/
│   ├── alembic/                 # Alembic database migration environment & revisions
│   ├── app/
│   │   ├── api/v1/endpoints/    # REST & WS endpoints (health, auth, users, audit_logs, servers, monitoring, alerts, incidents, notifications, reports)
│   │   ├── core/                # App settings, security, JWT rotation, Fernet encryption, RBAC policy matrix
│   │   ├── database/            # SQLAlchemy async/sync engines, session makers, idempotent seeding
│   │   ├── models/              # User, Role, RevokedToken, Server, ServerGroup, ServerMetric, Alert, AlertThreshold, Incident, IncidentNote, AuditLog
│   │   ├── monitoring/          # Secure SSH Paramiko engine, collector, whitelisted Linux commands
│   │   ├── notifications/       # Telegram Bot API and Discord Webhook dispatchers
│   │   ├── schemas/             # Pydantic v2 validation and serialization schemas
│   │   ├── services/            # Business logic, alert cooldowns, WebSocket manager, audit logging
│   │   ├── workers/             # Celery background tasks and beat scheduling engine
│   │   └── main.py              # FastAPI application entrypoint, lifespan poller, CORS, exception handlers
│   └── tests/                   # Pytest suite (health, RBAC, security pentest, monitoring, incidents, load)
├── deployment/
│   ├── docker/                  # Production Dockerfiles (Backend, Frontend, Demo Linux Node)
│   └── nginx/                   # Nginx reverse proxy & TLS template configuration
├── docs/
│   ├── architecture/            # System design and component diagrams
│   ├── api/                     # REST & WebSocket API reference documentation
│   ├── database/                # Relational schema and ER model
│   └── user-guide/              # Getting started guide and operations runbook
├── scripts/
│   ├── setup_dev.bat            # One-click Windows development bootstrapper
│   ├── setup_dev.sh             # One-click Linux/macOS bootstrapper
│   ├── backup_db.sh             # Automated Linux PostgreSQL/SQLite backup script
│   ├── backup_db.ps1            # Automated Windows PowerShell backup script
│   └── generate_keys.py         # Cryptographic key & SSH pair generator
├── docker-compose.yml           # Multi-container orchestration (API, Worker, Beat, Postgres, Redis, Frontend, Demo Node)
├── .env.example                 # Configuration environment template
└── README.md                    # Project documentation and handbook
```

---

## 3. Technology Stack

- **Frontend**: React 18, TypeScript 5, Vite 5, Tailwind CSS, Recharts, Lucide Icons, Axios, React Router v6.
- **Backend**: Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2, AsyncIO, WebSockets.
- **SSH Engine**: Paramiko with Host Key Policies, Fernet-encrypted credentials at rest, Whitelisted Linux Operations.
- **Database**: PostgreSQL 16 + Alembic migrations (with SQLite async fallback for standalone dev/testing).
- **Background Worker**: Redis 7, Celery Worker & Celery Beat (plus lightweight in-process poller for standalone dev).
- **Notifications**: Telegram Bot API, Discord Webhook embeds.
- **Deployment**: Docker, Docker Compose, Nginx reverse proxy.

---

## 4. Development Phases Roadmap

- [x] **Phase 1 — Initialization**: Monorepo scaffolding, Git repo, environment configuration, passing test suite, functional Frontend and Backend.
- [x] **Phase 2 — Database and Authentication**: PostgreSQL integration, Alembic migrations, JWT authentication + refresh rotation + revocation, RBAC (Superadmin, Admin, Operator, Viewer), immutable audit logs.
- [x] **Phase 3 — Server Management**: Server inventory CRUD, Fernet credential encryption at rest, SSH connectivity testing and fleet search/edit UI.
- [x] **Phase 4 — SSH Monitoring Engine**: Paramiko metric collector for CPU, cores, load, memory, disk, network I/O, uptime, OS/kernel, processes, and whitelisted command enforcement.
- [x] **Phase 5 — Real-time Dashboard**: Authenticated WebSocket telemetry stream + polling fallback, interactive Recharts graphs, live status indicators.
- [x] **Phase 6 — Alert & Incident Engine**: Configurable global & per-server thresholds, anomaly evaluation, cooldown flood prevention, Telegram & Discord dispatch, incident workflow & investigation notes.
- [x] **Phase 7 — Historical Data & Reporting**: Time-windowed aggregation, SLA availability metrics, MTTR calculation, CSV/JSON/HTML-PDF export.
- [x] **Phase 8 — Security & Rigorous Testing**: Command-injection whitelist tests, JWT tampering & RBAC boundary checks, multi-host concurrent polling load tests.
- [x] **Phase 9 — Production Deployment**: Docker Compose orchestration, Nginx reverse proxy with WebSocket/TLS support, automated database backup scripts.
- [x] **Phase 10 — Documentation & Handover**: Complete API reference, Getting Started guide, and Operations Runbook (`docs/user-guide/operations-runbook.md`).

---

## 5. Verification & Testing

To run the automated backend test suite:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

To type-check and build the frontend:

```powershell
cd frontend
npm.cmd run build
```
