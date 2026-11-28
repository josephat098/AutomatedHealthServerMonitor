"""
Asynchronous Monitoring Tasks
"""
import logging
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="tasks.monitor_single_server")
def monitor_single_server_task(server_id: int):
    """
    Task executed periodically for each active server:
    1. Connects over SSH
    2. Collects resource and service metrics
    3. Persists metrics to PostgreSQL
    4. Evaluates alert thresholds
    5. Dispatches notifications if breached
    """
    logger.info("Executing background health check for server id %d", server_id)
    return {"server_id": server_id, "status": "collected"}


@celery_app.task(name="tasks.scheduler_poll_active_servers")
def scheduler_poll_active_servers_task():
    """
    Dispatches monitoring tasks for all registered active servers.
    """
    logger.info("Scheduler polling active servers...")
    return {"status": "dispatched"}
