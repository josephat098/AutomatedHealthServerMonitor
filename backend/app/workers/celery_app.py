"""
Celery Background Application Configuration
Supports full Celery + Redis execution in production/Docker while safely
degrading to a local no-op task decorator when Celery is omitted in dev/test.
"""
from app.core.config import settings

try:
    from celery import Celery  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - lightweight local dev fallback
    Celery = None  # type: ignore[assignment]


class _LocalTaskFallback:
    """Lightweight decorator shim when Celery is not installed locally."""

    def __init__(self) -> None:
        self.conf: dict = {}

    def task(self, *args, **kwargs):
        def _decorator(fn):
            fn.delay = fn
            return fn

        return _decorator


if Celery is not None:
    celery_app = Celery(
        "server_monitor_tasks",
        broker=settings.CELERY_BROKER_URL,
        backend=settings.CELERY_RESULT_BACKEND,
    )
    celery_app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
        task_track_started=True,
        task_time_limit=120,
        beat_schedule={
            "poll-active-servers-every-60s": {
                "task": "tasks.scheduler_poll_active_servers",
                "schedule": float(settings.DEFAULT_MONITORING_INTERVAL_SECONDS),
            }
        },
    )
else:  # pragma: no cover
    celery_app = _LocalTaskFallback()
