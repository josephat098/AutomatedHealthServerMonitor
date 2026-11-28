# API Endpoints Specification

Base URL: `/api/v1`
Interactive Swagger UI: `http://localhost:8000/docs`

| Feature | Method | Endpoint | Description |
| :--- | :--- | :--- | :--- |
| **System** | `GET` | `/health` | Health status of API, database, and background workers |
| **Auth** | `POST` | `/auth/login` | OAuth2 password flow, returns signed JWT |
| **Auth** | `GET` | `/auth/me` | Current authenticated user context & roles |
| **Auth** | `POST` | `/auth/logout` | Session termination |
| **Servers** | `GET` | `/servers` | List all registered remote Linux hosts |
| **Servers** | `POST` | `/servers` | Register a new server with SSH configuration |
| **Servers** | `GET` | `/servers/{id}` | Inspect specific server configuration & metadata |
| **Servers** | `PUT` | `/servers/{id}` | Update server connection parameters |
| **Servers** | `DELETE` | `/servers/{id}` | De-register server from monitoring pool |
| **Servers** | `POST` | `/servers/{id}/test-connection` | Perform instantaneous SSH handshake test |
| **Monitoring** | `GET` | `/monitoring/overview` | Aggregated fleet status metrics & alert counts |
| **Monitoring** | `GET` | `/monitoring/{server_id}` | Most recent resource metric snapshot |
| **Monitoring** | `GET` | `/monitoring/{server_id}/history` | Historical telemetry time-series |
| **Alerts** | `GET` | `/alerts` | Query active or historical alerts |
| **Alerts** | `POST` | `/alerts/thresholds` | Configure CPU, RAM, Disk alert thresholds |
| **Alerts** | `PUT` | `/alerts/{id}/acknowledge` | Acknowledge active alert |
| **Incidents** | `GET` | `/incidents` | Query incident history |
| **Incidents** | `POST` | `/incidents/{id}/notes` | Add investigation note to an incident |
| **Incidents** | `PUT` | `/incidents/{id}/resolve` | Mark incident as resolved |
| **Notifications** | `GET` | `/notifications` | Inspect notification channel configurations |
| **Notifications** | `POST` | `/notifications/test` | Trigger test alert to Telegram or Discord |
| **Reports** | `GET` | `/reports/summary` | Aggregate availability SLA summary |
| **Reports** | `GET` | `/reports/export` | Export CSV/JSON telemetry logs |
