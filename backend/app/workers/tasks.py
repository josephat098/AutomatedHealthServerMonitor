"""
Asynchronous Monitoring Tasks (Celery + Standalone Async Helpers)
"""
import asyncio
from datetime import datetime, timezone
import logging
from typing import Any, Dict, List
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.database.session import _build_async_engine
from app.models.server import Server
from app.services.metric_service import MetricService
from app.services.server_service import ServerService
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


async def poll_single_server_async(
    session: AsyncSession,
    server_id: int,
    simulate: bool = False,
) -> Dict[str, Any]:
    server = await session.get(Server, server_id)
    if not server or not server.is_active:
        return {"server_id": server_id, "status": "skipped", "reason": "not_found_or_inactive"}

    success, message, _, alerts_triggered = await MetricService.poll_server(
        session,
        server,
        simulate=simulate,
    )
    await session.commit()
    return {
        "server_id": server_id,
        "status": "collected" if success else "failed",
        "server_status": server.status.value,
        "alerts_triggered": alerts_triggered,
        "message": message,
    }


async def scheduler_poll_active_servers_async(
    session: AsyncSession,
    respect_interval: bool = True,
    simulate: bool = False,
) -> Dict[str, Any]:
    servers = await ServerService.get_all_active_servers(session)
    now = datetime.now(timezone.utc)
    dispatched_ids: List[int] = []
    succeeded = 0
    failed = 0
    alerts_total = 0

    for server in servers:
        if not simulate and not server.encrypted_credentials:
            continue
        if respect_interval and server.last_check_at is not None:
            elapsed = (now - _ensure_utc(server.last_check_at)).total_seconds()
            if elapsed < server.monitoring_interval:
                continue

        dispatched_ids.append(server.id)
        ok, _, _, alerts_triggered = await MetricService.poll_server(
            session,
            server,
            simulate=simulate,
        )
        if ok:
            succeeded += 1
        else:
            failed += 1
        alerts_total += alerts_triggered

    await session.commit()
    return {
        "status": "completed",
        "polled_count": len(dispatched_ids),
        "server_ids": dispatched_ids,
        "succeeded": succeeded,
        "failed": failed,
        "alerts_triggered": alerts_total,
    }


async def _run_with_isolated_session(coro_factory):
    worker_engine = _build_async_engine(settings.DATABASE_URL)
    session_maker = async_sessionmaker(
        bind=worker_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    try:
        async with session_maker() as session:
            return await coro_factory(session)
    finally:
        await worker_engine.dispose()


@celery_app.task(name="tasks.monitor_single_server")
def monitor_single_server_task(server_id: int, simulate: bool = False) -> Dict[str, Any]:
    """
    Task executed periodically for each active server:
    1. Connects over SSH
    2. Collects resource and service metrics
    3. Persists metrics to database
    4. Evaluates alert thresholds & cooldowns
    5. Dispatches Telegram / Discord notifications if breached
    """
    logger.info("Executing background health check for server id %d", server_id)
    return asyncio.run(
        _run_with_isolated_session(
            lambda session: poll_single_server_async(session, server_id, simulate=simulate)
        )
    )


@celery_app.task(name="tasks.scheduler_poll_active_servers")
def scheduler_poll_active_servers_task(respect_interval: bool = True, simulate: bool = False) -> Dict[str, Any]:
    """
    Polls all active registered servers whose monitoring interval has elapsed.
    """
    logger.info("Scheduler polling active servers...")
    return asyncio.run(
        _run_with_isolated_session(
            lambda session: scheduler_poll_active_servers_async(
                session,
                respect_interval=respect_interval,
                simulate=simulate,
            )
        )
    )
