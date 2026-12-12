import pytest
from httpx import AsyncClient

from app.core.config import settings


async def _login(client: AsyncClient, username: str, password: str) -> dict:
    resp = await client.post(
        "/api/v1/auth/login/json",
        json={"username": username, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.asyncio
async def test_superadmin_login_me_refresh_and_logout(async_client: AsyncClient):
    # OAuth2 form login
    form_resp = await async_client.post(
        "/api/v1/auth/login",
        data={
            "username": settings.FIRST_SUPERADMIN_USERNAME,
            "password": settings.FIRST_SUPERADMIN_PASSWORD,
        },
    )
    assert form_resp.status_code == 200
    tokens = form_resp.json()
    assert tokens["token_type"] == "bearer"
    assert tokens["user"]["role"]["name"] == "super_admin"
    assert "users:create" in tokens["user"]["permissions"]

    access_token = tokens["access_token"]
    refresh_token = tokens["refresh_token"]

    # /auth/me
    me_resp = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["username"] == settings.FIRST_SUPERADMIN_USERNAME

    # Refresh token rotation
    refresh_resp = await async_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_resp.status_code == 200
    rotated = refresh_resp.json()
    assert rotated["refresh_token"] != refresh_token

    # Reusing consumed refresh token must fail
    reuse_resp = await async_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert reuse_resp.status_code == 401

    # Logout revokes current access + refresh token
    new_access = rotated["access_token"]
    new_refresh = rotated["refresh_token"]
    logout_resp = await async_client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {new_access}"},
        json={"refresh_token": new_refresh},
    )
    assert logout_resp.status_code == 200

    revoked_me = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {new_access}"},
    )
    assert revoked_me.status_code == 401


@pytest.mark.asyncio
async def test_users_crud_rbac_and_audit_logs(async_client: AsyncClient):
    super_tokens = await _login(
        async_client,
        settings.FIRST_SUPERADMIN_USERNAME,
        settings.FIRST_SUPERADMIN_PASSWORD,
    )
    super_headers = {"Authorization": f"Bearer {super_tokens['access_token']}"}

    # Roles listing
    roles_resp = await async_client.get("/api/v1/users/roles", headers=super_headers)
    assert roles_resp.status_code == 200
    role_names = {r["name"] for r in roles_resp.json()}
    assert {"super_admin", "admin", "operator", "viewer"} <= role_names

    # Superadmin creates an Admin and a Viewer
    admin_resp = await async_client.post(
        "/api/v1/users",
        headers=super_headers,
        json={
            "email": "admin.test@servermonitor.local",
            "username": "admin_test",
            "password": "AdminPassword123!",
            "full_name": "Test Admin",
            "role_name": "admin",
        },
    )
    assert admin_resp.status_code == 201, admin_resp.text
    admin_id = admin_resp.json()["id"]

    viewer_resp = await async_client.post(
        "/api/v1/users",
        headers=super_headers,
        json={
            "email": "viewer.test@servermonitor.local",
            "username": "viewer_test",
            "password": "ViewerPassword123!",
            "full_name": "Test Viewer",
            "role_name": "viewer",
        },
    )
    assert viewer_resp.status_code == 201, viewer_resp.text
    viewer_id = viewer_resp.json()["id"]

    # Viewer cannot list users or read audit logs
    viewer_tokens = await _login(async_client, "viewer_test", "ViewerPassword123!")
    viewer_headers = {"Authorization": f"Bearer {viewer_tokens['access_token']}"}
    assert (await async_client.get("/api/v1/users", headers=viewer_headers)).status_code == 403
    assert (await async_client.get("/api/v1/audit-logs", headers=viewer_headers)).status_code == 403

    # Admin can promote viewer to operator, but cannot create a super_admin
    admin_tokens = await _login(async_client, "admin_test", "AdminPassword123!")
    admin_headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}

    escalate_resp = await async_client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "email": "rogue.super@servermonitor.local",
            "username": "rogue_super",
            "password": "Password123!",
            "role_name": "super_admin",
        },
    )
    assert escalate_resp.status_code == 403

    promote_resp = await async_client.put(
        f"/api/v1/users/{viewer_id}",
        headers=admin_headers,
        json={"role_name": "operator"},
    )
    assert promote_resp.status_code == 200, promote_resp.text
    assert promote_resp.json()["role"]["name"] == "operator"

    # Old viewer token was invalidated by token_version increment on role change
    stale_me = await async_client.get("/api/v1/auth/me", headers=viewer_headers)
    assert stale_me.status_code == 401

    # Audit logs recorded actions
    logs_resp = await async_client.get("/api/v1/audit-logs", headers=admin_headers)
    assert logs_resp.status_code == 200
    actions = {item["action"] for item in logs_resp.json()}
    assert "USER_CREATED" in actions
    assert "USER_UPDATED" in actions
    assert "AUTH_LOGIN_SUCCESS" in actions

    # Cleanup created test users as superadmin
    assert (await async_client.delete(f"/api/v1/users/{viewer_id}", headers=super_headers)).status_code == 204
    assert (await async_client.delete(f"/api/v1/users/{admin_id}", headers=super_headers)).status_code == 204
