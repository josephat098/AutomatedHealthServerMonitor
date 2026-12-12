from unittest.mock import patch

import pytest
from httpx import AsyncClient

from app.core.config import settings
from app.models.metric import ServerMetric


async def _login_headers(client: AsyncClient) -> dict:
    resp = await client.post(
        "/api/v1/auth/login/json",
        json={
            "username": settings.FIRST_SUPERADMIN_USERNAME,
            "password": settings.FIRST_SUPERADMIN_PASSWORD,
        },
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.mark.asyncio
async def test_live_polling_thresholds_alerts_and_recovery(async_client: AsyncClient):
    headers = await _login_headers(async_client)

    # Register a test server
    srv_resp = await async_client.post(
        "/api/v1/servers",
        headers=headers,
        json={
            "name": "MVP Telemetry Host",
            "hostname": "10.0.0.10",
            "ssh_port": 22,
            "ssh_username": "monitor",
            "auth_type": "password",
            "password": "ssh-password-123",
        },
    )
    assert srv_resp.status_code == 201
    server_id = srv_resp.json()["id"]

    # Configure global thresholds explicitly
    th_get = await async_client.get("/api/v1/alerts/thresholds", headers=headers)
    assert th_get.status_code == 200
    assert th_get.json()["cpu_critical_percent"] == 90.0

    th_set = await async_client.post(
        "/api/v1/alerts/thresholds",
        headers=headers,
        json={
            "cpu_warning_percent": 70.0,
            "cpu_critical_percent": 90.0,
            "memory_warning_percent": 80.0,
            "memory_critical_percent": 95.0,
            "disk_warning_percent": 80.0,
            "disk_critical_percent": 90.0,
            "cooldown_minutes": 15,
            "is_enabled": True,
        },
    )
    assert th_set.status_code == 200

    # 1. Mocked live SSH poll breaching critical CPU & warning memory
    high_metric = ServerMetric(
        server_id=server_id,
        cpu_usage_percent=94.5,
        memory_total_mb=4096.0,
        memory_used_mb=3400.0,
        memory_free_mb=696.0,
        memory_usage_percent=83.01,
        disk_total_gb=100.0,
        disk_used_gb=50.0,
        disk_free_gb=50.0,
        disk_usage_percent=50.0,
        uptime_seconds=3600,
    )
    with patch("app.services.metric_service._sync_collect_metrics", return_value=(high_metric, None)):
        poll_high = await async_client.post(f"/api/v1/monitoring/{server_id}/poll", headers=headers)
        assert poll_high.status_code == 200, poll_high.text
        body = poll_high.json()
        assert body["success"] is True
        assert body["status"] == "critical"
        assert body["alerts_triggered"] == 2
        assert body["metric"]["cpu_usage_percent"] == 94.5

    # Active alerts and open incident should exist
    alerts_resp = await async_client.get("/api/v1/alerts?status=active", headers=headers)
    assert alerts_resp.status_code == 200
    alerts = [a for a in alerts_resp.json() if a["server_id"] == server_id]
    assert len(alerts) == 2

    incidents_resp = await async_client.get("/api/v1/incidents?status=open", headers=headers)
    assert incidents_resp.status_code == 200
    incidents = [i for i in incidents_resp.json() if i["server_id"] == server_id]
    assert len(incidents) == 1

    # Acknowledge one alert
    ack_resp = await async_client.put(f"/api/v1/alerts/{alerts[0]['id']}/acknowledge", headers=headers)
    assert ack_resp.status_code == 200
    assert ack_resp.json()["status"] == "acknowledged"

    # Latest + timeseries + reports endpoints reflect real persisted metrics
    latest_resp = await async_client.get("/api/v1/monitoring/latest", headers=headers)
    assert latest_resp.status_code == 200
    assert str(server_id) in latest_resp.json()

    ts_resp = await async_client.get("/api/v1/monitoring/timeseries", headers=headers)
    assert ts_resp.status_code == 200
    assert len(ts_resp.json()) >= 1

    summary_resp = await async_client.get("/api/v1/reports/summary", headers=headers)
    assert summary_resp.status_code == 200
    assert summary_resp.json()["total_metrics_collected"] >= 1

    export_csv = await async_client.get("/api/v1/reports/export?format=csv", headers=headers)
    assert export_csv.status_code == 200
    assert "cpu_usage_percent" in export_csv.text

    # 2. Simulated normal poll brings server back online & resolves active/acknowledged alerts
    poll_recover = await async_client.post(
        f"/api/v1/monitoring/{server_id}/poll?simulate=true&profile=normal",
        headers=headers,
    )
    assert poll_recover.status_code == 200
    assert poll_recover.json()["status"] == "online"

    resolved_alerts = await async_client.get("/api/v1/alerts?status=resolved", headers=headers)
    assert resolved_alerts.status_code == 200
    assert len([a for a in resolved_alerts.json() if a["server_id"] == server_id]) == 2

    # Cleanup
    assert (await async_client.delete(f"/api/v1/servers/{server_id}", headers=headers)).status_code == 204
