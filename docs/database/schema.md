# Database Schema & Entity Relational Model

The system utilizes PostgreSQL with SQLAlchemy ORM and Alembic migrations.

## Entity Relationship Overview

```mermaid
erDiagram
    ROLES ||--o{ USERS : "assigned to"
    USERS ||--o{ AUDIT_LOGS : "performed"
    USERS ||--o{ INCIDENT_NOTES : "authored"
    SERVER_GROUPS ||--o{ SERVERS : "organizes"
    SERVERS ||--o{ SERVER_METRICS : "records"
    SERVERS ||--o{ ALERTS : "triggers"
    SERVERS ||--o{ ALERT_THRESHOLDS : "configures"
    SERVERS ||--o{ INCIDENTS : "associates"
    INCIDENTS ||--o{ INCIDENT_NOTES : "contains"
    ALERTS ||--o| INCIDENTS : "escalates to"
```

## Key Entities
- **roles**: Role-based access levels (`super_admin`, `admin`, `operator`, `viewer`).
- **users**: Accounts, hashed bcrypt passwords, and active state.
- **servers**: Hostnames, ports, SSH user, encrypted key references, and real-time status.
- **server_metrics**: Time-series CPU, RAM, disk, network, processes, and uptime telemetry.
- **alert_thresholds**: Configurable threshold values per server or cluster default.
- **alerts**: Recorded threshold breach events with severity and acknowledgment state.
- **incidents**: Escalated anomalies requiring root cause investigation and resolution.
- **audit_logs**: Immutable administrative action records with timestamps and source IPs.
