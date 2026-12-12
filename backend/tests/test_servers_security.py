from unittest.mock import patch

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import settings
from app.core.security import decrypt_secret, encrypt_secret
from app.database.session import AsyncSessionLocal
from app.models.server import Server


async def _get_token(client: AsyncClient, username: str, password: str) -> str:
    resp = await client.post(
        "/api/v1/auth/login/json",
        json={"username": username, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_fernet_secret_roundtrip():
    secret = "SuperSecretSshPassword!123"
    encrypted = encrypt_secret(secret)
    assert encrypted is not None
    assert encrypted != secret
    assert decrypt_secret(encrypted) == secret
    assert encrypt_secret(None) is None
    assert decrypt_secret(None) is None


@pytest.mark.asyncio
async def test_protected_endpoints_require_auth_and_rbac(async_client: AsyncClient):
    for path in (
        "/api/v1/servers",
        "/api/v1/alerts",
        "/api/v1/incidents",
        "/api/v1/notifications",
        "/api/v1/reports/summary",
    ):
        resp = await async_client.get(path)
        assert resp.status_code == 401, f"Expected 401 on {path}, got {resp.status_code}"

    super_token = await _get_token(
        async_client,
        settings.FIRST_SUPERADMIN_USERNAME,
        settings.FIRST_SUPERADMIN_PASSWORD,
    )
    super_headers = {"Authorization": f"Bearer {super_token}"}

    # Create a viewer user
    create_viewer = await async_client.post(
        "/api/v1/users",
        headers=super_headers,
        json={
            "email": "viewer.sec@servermonitor.local",
            "username": "viewer_sec",
            "password": "ViewerPassword123!",
            "role_name": "viewer",
        },
    )
    assert create_viewer.status_code == 201, create_viewer.text
    viewer_id = create_viewer.json()["id"]

    viewer_token = await _get_token(async_client, "viewer_sec", "ViewerPassword123!")
    viewer_headers = {"Authorization": f"Bearer {viewer_token}"}

    # Viewer can read servers/alerts/reports, cannot create server or configure thresholds
    assert (await async_client.get("/api/v1/servers", headers=viewer_headers)).status_code == 200
    assert (await async_client.get("/api/v1/alerts", headers=viewer_headers)).status_code == 200
    assert (await async_client.get("/api/v1/reports/summary", headers=viewer_headers)).status_code == 200

    denied_create = await async_client.post(
        "/api/v1/servers",
        headers=viewer_headers,
        json={
            "name": "Blocked Host",
            "hostname": "10.0.0.5",
            "ssh_port": 22,
            "ssh_username": "root",
            "auth_type": "password",
            "password": "secret",
        },
    )
    assert denied_create.status_code == 403

    denied_threshold = await async_client.post(
        "/api/v1/alerts/thresholds",
        headers=viewer_headers,
        json={"cpu_warning_percent": 70.0},
    )
    assert denied_threshold.status_code == 403

    assert (await async_client.delete(f"/api/v1/users/{viewer_id}", headers=super_headers)).status_code == 204


@pytest.mark.asyncio
async def test_server_encrypted_credentials_and_ssh_connection_test(async_client: AsyncClient):
    super_token = await _get_token(
        async_client,
        settings.FIRST_SUPERADMIN_USERNAME,
        settings.FIRST_SUPERADMIN_PASSWORD,
    )
    headers = {"Authorization": f"Bearer {super_token}"}

    plaintext_password = "MonitorTestPassword99!"
    create_resp = await async_client.post(
        "/api/v1/servers",
        headers=headers,
        json={
            "name": "Demo Linux Node",
            "hostname": "127.0.0.1",
            "ssh_port": 2222,
            "ssh_username": "monitor_user",
            "auth_type": "password",
            "password": plaintext_password,
            "tags": "demo,linux",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    server_data = create_resp.json()
    server_id = server_data["id"]
    assert "encrypted_credentials" not in server_data
    assert "password" not in server_data

    # Verify DB stores ciphertext, not plaintext
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Server).where(Server.id == server_id))
        db_server = result.scalars().first()
        assert db_server is not None
        assert db_server.encrypted_credentials is not None
        assert db_server.encrypted_credentials != plaintext_password
        assert decrypt_secret(db_server.encrypted_credentials) == plaintext_password

    # Mocked SSH success check
    with patch(
        "app.services.server_service._sync_probe_ssh",
        return_value=(True, 14.25, "SSH handshake and host check successful for 127.0.0.1:2222", "Linux 6.1 x86_64"),
    ) as mock_probe:
        test_ok = await async_client.post(f"/api/v1/servers/{server_id}/test-connection", headers=headers)
        assert test_ok.status_code == 200
        body = test_ok.json()
        assert body["success"] is True
        assert body["latency_ms"] == 14.25
        assert body["details"]["kernel"] == "Linux 6.1 x86_64"
        mock_probe.assert_called_once()
        # Confirm decrypted credential was passed to probe
        assert mock_probe.call_args.args[4] == plaintext_password

    server_after_ok = (await async_client.get(f"/api/v1/servers/{server_id}", headers=headers)).json()
    assert server_after_ok["status"] == "online"
    assert server_after_ok["last_error"] is None

    # Mocked SSH failure check
    with patch(
        "app.services.server_service._sync_probe_ssh",
        return_value=(False, 5.1, "Failed to connect to 127.0.0.1:2222 - Connection refused", None),
    ):
        test_fail = await async_client.post(f"/api/v1/servers/{server_id}/test-connection", headers=headers)
        assert test_fail.status_code == 200
        fail_body = test_fail.json()
        assert fail_body["success"] is False
        assert "Connection refused" in fail_body["message"]

    server_after_fail = (await async_client.get(f"/api/v1/servers/{server_id}", headers=headers)).json()
    assert server_after_fail["status"] == "offline"
    assert "Connection refused" in server_after_fail["last_error"]

    # Cleanup
    del_resp = await async_client.delete(f"/api/v1/servers/{server_id}", headers=headers)
    assert del_resp.status_code == 204
