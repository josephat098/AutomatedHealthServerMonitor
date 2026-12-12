"""
Alert Evaluation and Threshold Breach Service
"""
from datetime import datetime, timedelta, timezone
import logging
from typing import List, Optional, Tuple
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.alert import Alert, AlertSeverity, AlertStatus, AlertThreshold
from app.models.incident import Incident, IncidentStatus
from app.models.server import Server, ServerStatus
from app.notifications.discord import DiscordNotifier
from app.notifications.telegram import TelegramNotifier

logger = logging.getLogger(__name__)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


async def _dispatch_alert_notifications(server: Server, alert: Alert) -> bool:
    """Best-effort webhook dispatch to configured Telegram and Discord channels."""
    dispatched = False
    text = (
        f"[{alert.severity.value.upper()}] {server.name} ({server.hostname})\n"
        f"{alert.message}"
    )
    if settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_DEFAULT_CHAT_ID:
        notifier = TelegramNotifier(settings.TELEGRAM_BOT_TOKEN, settings.TELEGRAM_DEFAULT_CHAT_ID)
        ok = await notifier.send_message(text)
        dispatched = dispatched or ok

    if settings.DISCORD_WEBHOOK_URL:
        color = 15158332 if alert.severity == AlertSeverity.CRITICAL else 15105570
        notifier = DiscordNotifier(settings.DISCORD_WEBHOOK_URL)
        ok = await notifier.send_embed(
            title=f"{alert.severity.value.upper()} Alert: {server.name}",
            description=alert.message,
            color=color,
            fields=[
                {"name": "Metric", "value": alert.metric_name, "inline": True},
                {"name": "Value", "value": f"{alert.current_value}%", "inline": True},
                {"name": "Threshold", "value": f"{alert.threshold_value}%", "inline": True},
            ],
        )
        dispatched = dispatched or ok
    return dispatched


async def _dispatch_recovery_notifications(server: Server, resolved_alerts: List[Alert]) -> bool:
    """Best-effort recovery notification when previously breaching metrics return to safe levels."""
    if not resolved_alerts:
        return False
    if not ((settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_DEFAULT_CHAT_ID) or settings.DISCORD_WEBHOOK_URL):
        return False

    metrics_summary = ", ".join(f"{a.metric_name} ({a.current_value:.1f}%)" for a in resolved_alerts)
    description = f"Recovered on '{server.name}' ({server.hostname}): {metrics_summary} returned below thresholds."
    dispatched = False

    if settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_DEFAULT_CHAT_ID:
        notifier = TelegramNotifier(settings.TELEGRAM_BOT_TOKEN, settings.TELEGRAM_DEFAULT_CHAT_ID)
        ok = await notifier.send_message(f"[RECOVERED] {description}")
        dispatched = dispatched or ok

    if settings.DISCORD_WEBHOOK_URL:
        notifier = DiscordNotifier(settings.DISCORD_WEBHOOK_URL)
        ok = await notifier.send_embed(
            title=f"Recovered: {server.name}",
            description=description,
            color=3066993,  # Green
            fields=[{"name": "Resolved Alerts", "value": str(len(resolved_alerts)), "inline": True}],
        )
        dispatched = dispatched or ok
    return dispatched


class AlertService:
    @staticmethod
    async def get_effective_threshold(
        db: AsyncSession,
        server_id: Optional[int] = None,
    ) -> AlertThreshold:
        if server_id is not None:
            server_rule = (
                await db.execute(
                    select(AlertThreshold).where(AlertThreshold.server_id == server_id)
                )
            ).scalars().first()
            if server_rule:
                return server_rule

        global_rule = (
            await db.execute(
                select(AlertThreshold).where(AlertThreshold.server_id.is_(None))
            )
        ).scalars().first()
        if global_rule:
            return global_rule

        return AlertThreshold(
            server_id=None,
            cpu_warning_percent=settings.THRESHOLD_CPU_WARNING,
            cpu_critical_percent=settings.THRESHOLD_CPU_CRITICAL,
            memory_warning_percent=settings.THRESHOLD_MEMORY_WARNING,
            memory_critical_percent=settings.THRESHOLD_MEMORY_CRITICAL,
            disk_warning_percent=settings.THRESHOLD_DISK_WARNING,
            disk_critical_percent=settings.THRESHOLD_DISK_CRITICAL,
            cooldown_minutes=settings.ALERT_COOLDOWN_MINUTES,
            is_enabled=True,
        )

    @staticmethod
    async def is_in_cooldown(
        db: AsyncSession,
        server_id: int,
        metric_name: str,
        severity: AlertSeverity,
        cooldown_minutes: int,
        now: datetime,
        exclude_alert_id: Optional[int] = None,
    ) -> bool:
        """
        Checks whether an alert of the same server/metric/severity was already created
        within `cooldown_minutes` to prevent external notification floods.
        """
        if cooldown_minutes <= 0:
            return False

        query = (
            select(Alert)
            .where(
                Alert.server_id == server_id,
                Alert.metric_name == metric_name,
                Alert.severity == severity,
            )
            .order_by(Alert.created_at.desc(), Alert.id.desc())
        )
        if exclude_alert_id is not None:
            query = query.where(Alert.id != exclude_alert_id)

        recent_alert = (await db.execute(query.limit(1))).scalars().first()
        if not recent_alert or not recent_alert.created_at:
            return False

        cutoff = now - timedelta(minutes=cooldown_minutes)
        return _ensure_utc(recent_alert.created_at) >= cutoff

    @staticmethod
    async def evaluate_thresholds(
        db: AsyncSession,
        server_id: int,
        cpu_usage: float,
        memory_usage: float,
        disk_usage: float,
    ) -> List[Alert]:
        server = await db.get(Server, server_id)
        if not server:
            return []

        threshold = await AlertService.get_effective_threshold(db, server_id)
        if not threshold.is_enabled:
            server.status = ServerStatus.ONLINE
            await db.flush()
            return []

        now = datetime.now(timezone.utc)
        checks: List[Tuple[str, str, float, float, float]] = [
            ("cpu_usage", "CPU", cpu_usage, threshold.cpu_warning_percent, threshold.cpu_critical_percent),
            ("memory_usage", "Memory", memory_usage, threshold.memory_warning_percent, threshold.memory_critical_percent),
            ("disk_usage", "Disk", disk_usage, threshold.disk_warning_percent, threshold.disk_critical_percent),
        ]

        triggered: List[Alert] = []
        newly_resolved: List[Alert] = []
        worst_status = ServerStatus.ONLINE

        for metric_name, label, value, warn_limit, crit_limit in checks:
            if value >= crit_limit:
                severity = AlertSeverity.CRITICAL
                limit_val = crit_limit
                worst_status = ServerStatus.CRITICAL
            elif value >= warn_limit:
                severity = AlertSeverity.WARNING
                limit_val = warn_limit
                if worst_status != ServerStatus.CRITICAL:
                    worst_status = ServerStatus.WARNING
            else:
                severity = None
                limit_val = 0.0

            existing_result = await db.execute(
                select(Alert).where(
                    Alert.server_id == server_id,
                    Alert.metric_name == metric_name,
                    Alert.status.in_([AlertStatus.ACTIVE, AlertStatus.ACKNOWLEDGED]),
                )
            )
            existing_alerts = list(existing_result.scalars().all())

            if severity is None:
                for active_alert in existing_alerts:
                    active_alert.status = AlertStatus.RESOLVED
                    active_alert.resolved_at = now
                    newly_resolved.append(active_alert)
                continue

            # Resolve lower-severity warning if escalated to critical, or skip duplicate
            already_covered = False
            for active_alert in existing_alerts:
                if active_alert.severity == severity or (
                    active_alert.severity == AlertSeverity.CRITICAL and severity == AlertSeverity.WARNING
                ):
                    active_alert.current_value = value
                    already_covered = True
                elif active_alert.severity == AlertSeverity.WARNING and severity == AlertSeverity.CRITICAL:
                    active_alert.status = AlertStatus.RESOLVED
                    active_alert.resolved_at = now

            if already_covered:
                continue

            message = (
                f"{label} utilization on '{server.name}' reached {value:.1f}% "
                f"(exceeds {severity.value} threshold of {limit_val:.1f}%)"
            )
            new_alert = Alert(
                server_id=server_id,
                metric_name=metric_name,
                current_value=round(value, 2),
                threshold_value=round(limit_val, 2),
                severity=severity,
                status=AlertStatus.ACTIVE,
                message=message,
            )
            db.add(new_alert)
            await db.flush()
            triggered.append(new_alert)

            if severity == AlertSeverity.CRITICAL:
                incident_title = f"{server.name}: Critical {label} threshold breached"
                open_inc = (
                    await db.execute(
                        select(Incident).where(
                            Incident.server_id == server_id,
                            Incident.title == incident_title,
                            Incident.status == IncidentStatus.OPEN,
                        )
                    )
                ).scalars().first()
                if not open_inc:
                    db.add(
                        Incident(
                            server_id=server_id,
                            alert_id=new_alert.id,
                            title=incident_title,
                            description=message,
                            status=IncidentStatus.OPEN,
                        )
                    )

            try:
                in_cooldown = await AlertService.is_in_cooldown(
                    db,
                    server_id=server_id,
                    metric_name=metric_name,
                    severity=severity,
                    cooldown_minutes=threshold.cooldown_minutes,
                    now=now,
                    exclude_alert_id=new_alert.id,
                )
                if in_cooldown:
                    logger.info(
                        "Alert notification suppressed by %dm cooldown for server %d (%s/%s)",
                        threshold.cooldown_minutes,
                        server_id,
                        metric_name,
                        severity.value,
                    )
                else:
                    await _dispatch_alert_notifications(server, new_alert)
            except Exception as exc:
                logger.warning("Alert notification dispatch skipped/failed: %s", str(exc))

        if newly_resolved and not triggered:
            try:
                await _dispatch_recovery_notifications(server, newly_resolved)
            except Exception as exc:
                logger.warning("Recovery notification dispatch skipped/failed: %s", str(exc))

        server.status = worst_status
        await db.flush()
        return triggered
