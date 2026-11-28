# Automated Remote Server Health Monitor - Architecture & System Design

## 1. System Overview
The **Automated Remote Server Health Monitor** is a centralized web platform designed for system administrators, DevOps teams, and network operators to manage and monitor heterogeneous remote Linux hosts over secure, agentless SSH connections.

```mermaid
flowchart TD
    Admin([Administrator]) -->|HTTPS| WebUI[React Vite Web Dashboard]
    WebUI -->|REST / JSON| FastAPIServer[FastAPI Backend Gateway]
    FastAPIServer -->|Async I/O| PostgreSQL[(PostgreSQL Database)]
    FastAPIServer -->|Task Dispatch| Redis[(Redis Broker)]
    Redis --> CeleryWorker[Celery Monitoring Engine]
    CeleryWorker -->|Strict Key SSH / Paramiko| RemoteServerA[Remote Linux Host A]
    CeleryWorker -->|Strict Key SSH / Paramiko| RemoteServerB[Remote Linux Host B]
    CeleryWorker -->|Raw Metrics| PostgreSQL
    CeleryWorker -->|Threshold Breach| AlertEngine[Alert & Anomaly Engine]
    AlertEngine -->|Webhook| Telegram[Telegram Bot API]
    AlertEngine -->|Webhook| Discord[Discord Channel]
```

## 2. Core Architectural Principles
1. **Agentless Architecture**: No proprietary monitoring daemon is required on the client machines. Monitoring utilizes standardized, read-only Linux interfaces (`/proc`, `ps`, `free`, `df`, `vmstat`).
2. **Defense in Depth**:
   - Least-privilege remote credentials.
   - Host-key validation preventing Man-in-the-Middle (MITM) attacks.
   - Symmetric encryption (AES-256) for credentials stored at rest.
   - Strict command whitelisting to eliminate remote command injection vectors.
3. **Decoupled Asynchronous Processing**:
   - HTTP API request lifecycles are independent of remote network latency.
   - Monitoring runs as background worker tasks orchestrated by Redis and Celery.
   - Slow or unresponsive remote servers fail safely with timeouts without crashing or delaying other host checks.
