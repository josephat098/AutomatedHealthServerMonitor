# API Endpoints Specification

Base URL: `/api/v1`
Interactive Swagger UI: `http://localhost:8000/docs`

| Feature | Method | Endpoint | Description |
| :--- | :--- | :--- | :--- |
| **System** | `GET` | `/health` | Health status of API, database dialect, and monitoring services |
| **Auth** | `POST` | `/auth/login` | OAuth2 password flow, returns JWT access and refresh tokens |
| **Auth** | `POST` | `/auth/login/json` | JSON credential login, returns JWT access and refresh tokens |
| **Auth** | `POST` | `/auth/refresh` | Rotates refresh token and issues a new token pair |
| **Auth** | `GET` | `/auth/me` | Current authenticated user context, role, and permissions |
| **Auth** | `POST` | `/auth/change-password` | Update current user password and invalidate existing sessions |
| **Auth** | `POST` | `/auth/logout` | Server-side token revocation for access and refresh tokens |
| **Users** | `GET` | `/users/roles` | List RBAC roles (`super_admin`, `admin`, `operator`, `viewer`) |
| **Users** | `GET` | `/users` | List system users with role, status, and search filters |
| **Users** | `POST` | `/users` | Create user account (privilege-escalation protected) |
| **Users** | `GET` | `/users/{id}` | Inspect user profile by ID |
| **Users** | `PUT` | `/users/{id}` | Update user profile, role assignment, active state, or password |
| **Users** | `DELETE` | `/users/{id}` | Delete user account (cannot delete self or last Superadmin) |
| **Audit** | `GET` | `/audit-logs` | Query immutable security and administrative audit logs |
| **Servers** | `GET` | `/servers` | List all registered remote Linux hosts |
| **Servers** | `POST` | `/servers` | Register a new server with encrypted SSH credentials |
| **Servers** | `GET` | `/servers/{id}` | Inspect specific server configuration & metadata |
| **Servers** | `PUT` | `/servers/{id}` | Update server connection parameters and polling settings |
| **Servers** | `DELETE` | `/servers/{id}` | De-register server from monitoring pool |
| **Servers** | `POST` | `/servers/{id}/test-connection` | Perform instantaneous SSH handshake and host probe test |
| **Monitoring** | `GET` | `/monitoring/overview` | Aggregated fleet status counts, active alerts, open incidents |
| **Monitoring** | `GET` | `/monitoring/latest` | Most recent metric snapshot keyed by server ID |
| **Monitoring** | `GET` | `/monitoring/timeseries` | Recent cluster-wide CPU, memory, and disk time-series |
| **Monitoring** | `POST` | `/monitoring/{server_id}/poll` | Trigger live SSH (or `?simulate=true`) metric poll & threshold evaluation |
| **Monitoring** | `GET` | `/monitoring/{server_id}` | Most recent resource metric snapshot for a server |
| **Monitoring** | `GET` | `/monitoring/{server_id}/history` | Historical telemetry time-series for a server |
| **Monitoring** | `WS` | `/monitoring/ws?token=<jwt>` | Authenticated real-time WebSocket stream for live telemetry events |
| **Alerts** | `GET` | `/alerts` | Query active, acknowledged, or resolved alerts (`status`, `severity`, `server_id`) |
| **Alerts** | `GET` | `/alerts/thresholds` | Retrieve global or per-server (`?server_id=`) effective thresholds |
| **Alerts** | `POST` | `/alerts/thresholds` | Save global or per-server CPU, RAM, Disk thresholds and cooldown |
| **Alerts** | `DELETE` | `/alerts/thresholds/{server_id}` | Reset server threshold override back to global defaults |
| **Alerts** | `PUT` | `/alerts/{id}/acknowledge` | Acknowledge active alert |
| **Incidents** | `GET` | `/incidents` | Query incident history and embedded investigation notes |
| **Incidents** | `GET` | `/incidents/{id}` | Retrieve single incident with full investigation timeline |
| **Incidents** | `POST` | `/incidents/{id}/notes` | Add investigation note to an incident |
| **Incidents** | `PUT` | `/incidents/{id}/status` | Transition incident status (`open`, `investigating`, `acknowledged`, `resolved`, `closed`) |
| **Incidents** | `PUT` | `/incidents/{id}/resolve` | Mark incident as resolved with resolution summary |
| **Notifications** | `GET` | `/notifications` | Inspect Telegram & Discord channel readiness status |
| **Notifications** | `POST` | `/notifications/test` | Trigger test alert to Telegram or Discord |
| **Reports** | `GET` | `/reports/summary` | Aggregate availability SLA, MTTR, and per-host averages (`?hours=`) |
| **Reports** | `GET` | `/reports/export` | Export telemetry logs in `csv`, `json`, or printable `html` format |
