import pytest
from httpx import AsyncClient

from app.core.config import settings


@pytest.mark.asyncio
async def test_root_endpoint(async_client: AsyncClient):
    response = await async_client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert "version" in data
    assert "documentation" in data


@pytest.mark.asyncio
async def test_health_check_endpoint(async_client: AsyncClient):
    response = await async_client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ["healthy", "operational"]
    assert "services" in data
    assert data["services"]["database"] == "operational"


@pytest.mark.asyncio
async def test_monitoring_overview_endpoint(async_client: AsyncClient):
    unauth = await async_client.get("/api/v1/monitoring/overview")
    assert unauth.status_code == 401

    login_resp = await async_client.post(
        "/api/v1/auth/login/json",
        json={
            "username": settings.FIRST_SUPERADMIN_USERNAME,
            "password": settings.FIRST_SUPERADMIN_PASSWORD,
        },
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    response = await async_client.get(
        "/api/v1/monitoring/overview",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "total_servers" in data
    assert "online_servers" in data
    assert "active_alerts" in data
