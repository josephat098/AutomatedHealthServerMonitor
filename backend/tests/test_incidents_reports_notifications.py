import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from app.core.config import settings
from app.database.session import AsyncSessionLocal
from app.models.metric import ServerMetric
from app.workers.tasks import poll_single_server_async, scheduler_poll_active_servers_async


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
async def test_incident_lifecycle_notes_mttr_and_reports_export(async_client: AsyncClient):
    headers = await _login_headers(async_client)

    srv_resp = await async_client.post(
        "/api/v1/servers",
        headers=headers,
        json={
            "name": "<XSS>Incident Node</XSS>",
            "hostname": "10.10.0.5",
            "ssh_port": 22,
            "ssh_username": "monitor",
            "auth_type": "password",
            "password": "secret-pass",
        },
    )
    assert srv_resp.status_code == 201
    server_id = srv_resp.json()["id"]

    # Trigger critical simulated poll -> creates open incidents
    poll = await async_client.post(
        f"/api/v1/monitoring/{server_id}/poll?simulate=true&profile=critical",
        headers=headers,
    )
    assert poll.status_code == 200
    assert poll.json()["alerts_triggered"] >= 1

    inc_list = await async_client.get(f"/api/v1/incidents?server_id={server_id}", headers=headers)
    assert inc_list.status_code == 200
    incidents = inc_list.json()
    assert len(incidents) >= 1
    inc_id = incidents[0]["id"]
    assert incidents[0]["server_name"] == "<XSS>Incident Node</XSS>"

    # Add investigation note via JSON body
    note_resp = await async_client.post(
        f"/api/v1/incidents/{inc_id}/notes",
        headers=headers,
        json={"note": "Verified runaway worker process via SSH"},
    )
    assert note_resp.status_code == 200
    assert note_resp.json()["author_username"] == settings.FIRST_SUPERADMIN_USERNAME

    # Transition status -> investigating -> resolve
    stat_resp = await async_client.put(
        f"/api/v1/incidents/{inc_id}/status",
        headers=headers,
        json={"status": "investigating"},
    )
    assert stat_resp.status_code == 200
    assert stat_resp.json()["status"] == "investigating"
    assert len(stat_resp.json()["notes"]) == 1

    res_resp = await async_client.put(
        f"/api/v1/incidents/{inc_id}/resolve",
        headers=headers,
        json={"summary": "Restarted service and verified CPU dropped"},
    )
    assert res_resp.status_code == 200
    assert res_resp.json()["status"] == "resolved"

    # Reports summary reflects resolved incident, MTTR, and per-server breakdown
    summary_resp = await async_client.get("/api/v1/reports/summary?hours=24", headers=headers)
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert summary["resolved_incidents"] >= 1
    assert summary["mean_time_to_recovery_minutes"] >= 0
    assert any(s["server_id"] == server_id for s in summary["servers"])

    # CSV, JSON, and HTML exports (verify HTML escapes <XSS>)
    csv_resp = await async_client.get(f"/api/v1/reports/export?format=csv&server_id={server_id}", headers=headers)
    assert csv_resp.status_code == 200
    assert "server_name" in csv_resp.text

    json_resp = await async_client.get(f"/api/v1/reports/export?format=json&server_id={server_id}", headers=headers)
    assert json_resp.status_code == 200
    assert json_resp.json()["count"] >= 1

    html_resp = await async_client.get(f"/api/v1/reports/export?format=html&server_id={server_id}", headers=headers)
    assert html_resp.status_code == 200
    assert "<XSS>Incident Node</XSS>" not in html_resp.text
    assert "&lt;XSS&gt;Incident Node&lt;/XSS&gt;" in html_resp.text

    assert (await async_client.delete(f"/api/v1/servers/{server_id}", headers=headers)).status_code == 204


@pytest.mark.asyncio
async def test_alert_cooldown_and_notification_dispatch(async_client: AsyncClient):
    headers = await _login_headers(async_client)

    srv_resp = await async_client.post(
        "/api/v1/servers",
        headers=headers,
        json={
            "name": "Cooldown Host",
            "hostname": "10.10.0.9",
            "ssh_port": 22,
            "ssh_username": "monitor",
            "auth_type": "password",
            "password": "secret",
        },
    )
    assert srv_resp.status_code == 201
    server_id = srv_resp.json()["id"]

    # Configure per-server threshold with 15m cooldown
    th_resp = await async_client.post(
        "/api/v1/alerts/thresholds",
        headers=headers,
        json={
            "server_id": server_id,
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
    assert th_resp.status_code == 200

    with (
        patch.object(settings, "TELEGRAM_BOT_TOKEN", "test-bot-token"),
        patch.object(settings, "TELEGRAM_DEFAULT_CHAT_ID", "-100123456"),
        patch.object(settings, "DISCORD_WEBHOOK_URL", "https://discord.example/webhook"),
        patch("app.notifications.telegram.TelegramNotifier.send_message", new=AsyncMock(return_value=True)) as tg_mock,
        patch("app.notifications.discord.DiscordNotifier.send_embed", new=AsyncMock(return_value=True)) as dc_mock,
    ):
        # 1st critical spike -> dispatches notifications (3 metrics: cpu, mem, disk)
        first_spike = await async_client.post(
            f"/api/v1/monitoring/{server_id}/poll?simulate=true&profile=critical",
            headers=headers,
        )
        assert first_spike.status_code == 200
        assert tg_mock.await_count == 3
        assert dc_mock.await_count == 3

        # Recovery -> dispatches recovery notification
        recovery = await async_client.post(
            f"/api/v1/monitoring/{server_id}/poll?simulate=true&profile=normal",
            headers=headers,
        )
        assert recovery.status_code == 200
        assert tg_mock.await_count == 4
        assert dc_mock.await_count == 4

        # 2nd critical spike immediately within 15m cooldown -> alert stored in DB, webhook flood suppressed!
        second_spike = await async_client.post(
            f"/api/v1/monitoring/{server_id}/poll?simulate=true&profile=critical",
            headers=headers,
        )
        assert second_spike.status_code == 200
        assert second_spike.json()["alerts_triggered"] == 3
        assert tg_mock.await_count == 4
        assert dc_mock.await_count == 4

        # /notifications and /notifications/test endpoints
        cfg = await async_client.get("/api/v1/notifications", headers=headers)
        assert cfg.status_code == 200
        assert cfg.json()["telegram_enabled"] is True
        assert cfg.json()["discord_enabled"] is True

        tg_test = await async_client.post(
            "/api/v1/notifications/test",
            headers=headers,
            json={"channel": "telegram", "target": "", "message": "Test TG"},
        )
        assert tg_test.status_code == 200
        assert tg_test.json()["success"] is True

        dc_test = await async_client.post(
            "/api/v1/notifications/test",
            headers=headers,
            json={"channel": "discord", "target": "", "message": "Test DC"},
        )
        assert dc_test.status_code == 200
        assert dc_test.json()["success"] is True

    # Reset server custom threshold
    del_th = await async_client.delete(f"/api/v1/alerts/thresholds/{server_id}", headers=headers)
    assert del_th.status_code == 204
    assert (await async_client.delete(f"/api/v1/servers/{server_id}", headers=headers)).status_code == 204


@pytest.mark.asyncio
async def test_worker_tasks_and_multihost_concurrent_polling(async_client: AsyncClient):
    headers = await _login_headers(async_client)

    server_ids = []
    for idx in range(10):
        resp = await async_client.post(
            "/api/v1/servers",
            headers=headers,
            json={
                "name": f"LoadNode-{idx:02d}",
                "hostname": f"10.20.0.{idx + 10}",
                "ssh_port": 22,
                "ssh_username": "monitor",
                "auth_type": "password",
                "password": "load-password",
                "monitoring_interval": 60,
            },
        )
        assert resp.status_code == 201
        server_ids.append(resp.json()["id"])

    # Concurrent multi-host polling load check across all 10 hosts
    def _mock_metric(server_id, *_args, **_kwargs):
        return (
            ServerMetric(
                server_id=server_id,
                cpu_usage_percent=28.5,
                memory_total_mb=4096.0,
                memory_used_mb=1536.0,
                memory_free_mb=2560.0,
                memory_usage_percent=37.5,
                disk_total_gb=80.0,
                disk_used_gb=24.0,
                disk_free_gb=56.0,
                disk_usage_percent=30.0,
                uptime_seconds=5000,
            ),
            None,
        )

    with patch("app.services.metric_service._sync_collect_metrics", side_effect=_mock_metric):
        results = await asyncio.gather(
            *(async_client.post(f"/api/v1/monitoring/{sid}/poll", headers=headers) for sid in server_ids)
        )
        assert all(r.status_code == 200 and r.json()["success"] is True for r in results)

        # Verify worker async helpers directly
        async with AsyncSessionLocal() as session:
            single = await poll_single_server_async(session, server_ids[0])
            assert single["status"] == "collected"

            sweep = await scheduler_poll_active_servers_async(session, respect_interval=False)
            assert sweep["status"] == "completed"
            assert sweep["polled_count"] >= len(server_ids)
            assert sweep["succeeded"] >= len(server_ids)

    for sid in server_ids:
        assert (await async_client.delete(f"/api/v1/servers/{sid}", headers=headers)).status_code == 204
