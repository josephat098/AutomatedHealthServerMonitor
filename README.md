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
    WebUI --> BackendAPI[Backend FastAPI]
    BackendAPI --> MonitoringEngine[Monitoring Engine]
    MonitoringEngine -->|Secure SSH| RemoteServers[Remote Linux Servers]
    RemoteServers --> Metrics[Metrics Collection]
    Metrics --> Database[(PostgreSQL DB)]
    Database --> LiveDashboard[Real-time Dashboard]
    Metrics --> AlertEngine[Alert Engine]
    AlertEngine --> Webhooks[Telegram / Discord]
```

---

## 2. Monorepo Folder Structure

```
automated-server-monitor/
├── frontend/
│   ├── src/
│   │   ├── assets/              # Icons and static media
│   │   ├── components/          # Reusable UI widgets (Navbar, Sidebar, StatCard, StatusBadge)
│   │   ├── contexts/            # React AuthContext and theme states
│   │   ├── hooks/               # Custom hooks (useAuth, useWebSocket)
│   │   ├── layouts/             # MainLayout and AuthLayout wrappers
│   │   ├── pages/               # Dashboard, Servers, Monitoring, Alerts, Incidents, Reports, Settings
│   │   ├── services/            # Axios API clients and interceptors
│   │   ├── types/               # TypeScript interfaces and telemetry models
│   │   ├── utils/               # Formatting and conversion utilities
│   │   ├── App.tsx              # Central React Router navigation table
│   │   ├── index.css            # Tailwind CSS configuration and dark theme styling
│   │   └── main.tsx             # Application DOM entry point
│   ├── index.html               # Single Page Application HTML host
│   ├── package.json             # NPM dependencies (React, Recharts, Lucide, Tailwind)
│   ├── tsconfig.json            # TypeScript bundler configuration
│   └── vite.config.ts           # Vite build and proxy settings
├── backend/
│   ├── app/
│   │   ├── api/v1/endpoints/    # REST endpoints (health, auth, servers, monitoring, alerts, incidents, reports)
│   │   ├── core/                # App settings, security, JWT token handling, bcrypt hashing
│   │   ├── database/            # SQLAlchemy async engine, session makers, Base model
│   │   ├── models/              # User, Server, ServerMetric, Alert, Incident, AuditLog ORM models
│   │   ├── monitoring/          # Secure SSH Paramiko engine, collector, whitelisted Linux commands
│   │   ├── notifications/       # Telegram Bot API and Discord Webhook dispatchers
│   │   ├── schemas/             # Pydantic v2 validation and serialization schemas
│   │   ├── services/            # Business logic and domain service operations
│   │   ├── workers/             # Celery background tasks and scheduling engine
│   │   └── main.py              # FastAPI application entrypoint, CORS, exception handlers
│   ├── tests/                   # Pytest automated test suite (health checks, API tests)
│   └── requirements.txt         # Python dependencies
├── deployment/
│   ├── docker/                  # Production Dockerfiles (Backend, Frontend, Demo Linux Node)
│   └── nginx/                   # Nginx reverse proxy configuration
├── docs/
│   ├── architecture/            # System design and component diagrams
│   ├── api/                     # REST API reference documentation
│   ├── database/                # Relational schema and ER model
│   └── user-guide/              # Installation and deployment manual
├── scripts/
│   ├── setup_dev.bat            # One-click Windows development bootstrapper
│   ├── setup_dev.sh             # One-click Linux/macOS bootstrapper
│   └── generate_keys.py         # Cryptographic key & SSH pair generator
├── docker-compose.yml           # Multi-container orchestration (API, Worker, Postgres, Redis, Frontend)
├── .env.example                 # Configuration environment template
├── .gitignore                   # Version control exclusion rules
└── README.md                    # Project documentation and handbook
```

---

## 3. Technology Stack

- **Frontend**: React 18, TypeScript 5, Vite 5, Tailwind CSS, Recharts, Lucide Icons, Axios, React Router v6.
- **Backend**: Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2, AsyncIO.
- **SSH Engine**: Paramiko with Strict Host Key Policies, Whitelisted Linux Operations.
- **Database**: PostgreSQL 16 (with SQLite async fallback for standalone dev mode).
- **Background Worker**: Redis 7, Celery.
- **Notifications**: Telegram Bot API, Discord Webhook embeds.
- **Deployment**: Docker, Docker Compose, Nginx.

---

## 4. Development Phases Roadmap

- [x] **Phase 1 — Initialization**: Monorepo scaffolding, Git repo, environment configuration, passing test suite, functional Frontend and Backend.
- [ ] **Phase 2 — Database and Authentication**: PostgreSQL integration, Alembic migrations, JWT authentication, RBAC (Superadmin, Admin, Operator, Viewer).
- [ ] **Phase 3 — Server Management**: Server inventory CRUD, SSH credential encryption (AES-256), connectivity testing.
- [ ] **Phase 4 — SSH Monitoring Engine**: Paramiko metric collector for CPU, memory, disk, network, uptime, and system services.
- [ ] **Phase 5 — Real-time Dashboard**: Live telemetry feeds, interactive Recharts graphs, status indicators.
- [ ] **Phase 6 — Alert & Incident Engine**: Configurable thresholds, anomaly evaluation, cooldown timers, Telegram & Discord dispatch.
- [ ] **Phase 7 — Historical Data & Reporting**: Time-series aggregation, SLA availability metrics, CSV/PDF export.
- [ ] **Phase 8 — Security & Rigorous Testing**: Penetration checks, mock attack vectors, multi-host load tests.
- [ ] **Phase 9 — Production Deployment**: Docker Compose VPS setup, HTTPS Nginx proxy, automated backup routines.
- [ ] **Phase 10 — Documentation & Handover**: Academic submission report, video demo, operations runbook.

---

## 5. Verification & Testing

To run the automated backend test suite:
```powershell
$env:PYTHONPATH="backend"
.\backend\.venv\Scripts\python.exe -m pytest backend/tests
```

To build and type-check the frontend:
```powershell
cd frontend
npm.cmd run build
```
