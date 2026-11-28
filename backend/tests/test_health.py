import pytest
from httpx import AsyncClient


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
    response = await async_client.get("/api/v1/monitoring/overview")
    assert response.status_code == 200
    data = response.json()
    assert "total_servers" in data
    assert "online_servers" in data
    assert "active_alerts" in data
