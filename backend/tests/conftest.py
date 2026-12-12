import os
from pathlib import Path
import tempfile

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Point tests at an isolated temporary SQLite database before importing app modules
_TEST_DB_PATH = Path(tempfile.gettempdir()) / f"health_monitor_pytest_{os.getpid()}.db"
os.environ["USE_POSTGRES"] = "False"
os.environ["ENABLE_BACKGROUND_POLLER"] = "False"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_DB_PATH.as_posix()}"
os.environ["SYNC_DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH.as_posix()}"

from app.database.seed import seed_roles_and_superadmin  # noqa: E402
from app.database.session import AsyncSessionLocal, engine, init_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest_asyncio.fixture(scope="session", autouse=True)
async def prepare_database():
    if _TEST_DB_PATH.exists():
        _TEST_DB_PATH.unlink()
    await init_db()
    async with AsyncSessionLocal() as session:
        await seed_roles_and_superadmin(session)
    yield
    await engine.dispose()
    if _TEST_DB_PATH.exists():
        try:
            _TEST_DB_PATH.unlink()
        except OSError:
            pass


@pytest_asyncio.fixture
async def async_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
