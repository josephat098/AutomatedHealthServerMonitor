"""
Asynchronous integration hook connecting the Autonomous SRE Diagnostic Agent
to the existing AlertService pipeline (`app/services/alert_service.py`).

Example hook inside `AlertService.evaluate_thresholds` (after `db.flush()`):

    from agent.integration_hook import schedule_sre_investigation

    schedule_sre_investigation({
        "alert_id": new_alert.id,
        "server_id": server.id,
        "server_name": server.name,
        "metric_name": metric_name,
        "current_value": round(value, 2),
        "threshold_value": round(limit_val, 2),
        "severity": severity.value,
        "message": message,
        "incident_id": open_inc.id if open_inc else None,
    })
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, Optional, Set, Union

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent.sre_agent import AutonomousSREAgent, IncidentReport
from agent.tools import SSHExecutorFn
from app.database.session import AsyncSessionLocal
from app.models.alert import Alert
from app.models.incident import Incident, IncidentNote
from app.models.user import User
from app.services.audit_service import AuditService

logger = logging.getLogger("server_monitor.sre_agent.hook")

# Strong references prevent background diagnostic tasks from being garbage-collected early
_BACKGROUND_TASKS: Set[asyncio.Task[Optional[IncidentReport]]] = set()


class AlertPayload(BaseModel):
    """Normalized alert payload accepted by `on_health_alert_triggered`."""

    server_id: int
    metric_name: str
    current_value: float
    threshold_value: float
    severity: str
    message: str
    alert_id: Optional[int] = None
    server_name: Optional[str] = None
    incident_id: Optional[int] = None


def _normalize_alert_payload(alert_payload: Union[AlertPayload, Alert, Dict[str, Any]]) -> AlertPayload:
    if isinstance(alert_payload, AlertPayload):
        return alert_payload
    if isinstance(alert_payload, Alert):
        return AlertPayload(
            alert_id=alert_payload.id,
            server_id=alert_payload.server_id,
            metric_name=alert_payload.metric_name,
            current_value=alert_payload.current_value,
            threshold_value=alert_payload.threshold_value,
            severity=alert_payload.severity.value,
            message=alert_payload.message,
        )
    return AlertPayload.model_validate(alert_payload)


def format_report_for_incident_note(report: IncidentReport) -> str:
    """Formats a structured `IncidentReport` as a human-readable investigation note."""
    evidence_lines = "\n".join(f"- {item}" for item in report.evidence) or "- (No extra evidence captured)"
    remediation = (
        f"`{report.proposed_remediation_command}` (REQUIRES HUMAN APPROVAL)"
        if report.proposed_remediation_command
        else "None proposed (manual review recommended)"
    )
    return (
        f"[Autonomous SRE Agent Diagnosis]\n"
        f"Severity: {report.severity.upper()}\n"
        f"Root Cause: {report.root_cause_summary}\n\n"
        f"Evidence:\n{evidence_lines}\n\n"
        f"Proposed Remediation: {remediation}"
    )


async def _persist_report_to_db(
    session: AsyncSession,
    payload: AlertPayload,
    report: IncidentReport,
) -> None:
    """Attaches the diagnosis to an open Incident (if any) and logs a security audit event."""
    await AuditService.log_event(
        session,
        action="SRE_AGENT_DIAGNOSIS_COMPLETED",
        resource_type="alert",
        resource_id=str(payload.alert_id or payload.server_id),
        details=(
            f"severity={report.severity} | "
            f"approval_required={report.requires_human_approval} | "
            f"root_cause={report.root_cause_summary[:180]}"
        ),
    )

    incident: Optional[Incident] = None
    if payload.incident_id is not None:
        incident = await session.get(Incident, payload.incident_id)
    elif payload.alert_id is not None:
        result = await session.execute(
            select(Incident).where(Incident.alert_id == payload.alert_id).limit(1)
        )
        incident = result.scalars().first()

    if incident is not None:
        # IncidentNote.user_id is NOT NULL FK to users.id; attach under first active admin/user
        system_author_id = (
            await session.execute(select(User.id).where(User.is_active == True).order_by(User.id.asc()).limit(1))  # noqa: E712
        ).scalar_one_or_none()
        if system_author_id is not None:
            session.add(
                IncidentNote(
                    incident_id=incident.id,
                    user_id=system_author_id,
                    note=format_report_for_incident_note(report),
                )
            )

    await session.commit()


async def on_health_alert_triggered(
    alert_payload: Union[AlertPayload, Alert, Dict[str, Any]],
    *,
    agent: Optional[AutonomousSREAgent] = None,
    db_session: Optional[AsyncSession] = None,
    ssh_executor: Optional[SSHExecutorFn] = None,
    persist: bool = False,
) -> IncidentReport:
    """
    Async trigger invoked when a server metric breaches an alert threshold.

    Runs the read-only Autonomous SRE Agent to diagnose the alert and returns
    a validated `IncidentReport`. When `persist=True`, records an audit log
    and attaches the report as an `IncidentNote` on any linked incident.
    """
    payload = _normalize_alert_payload(alert_payload)
    sre_agent = agent or AutonomousSREAgent()

    logger.info(
        "Triggering Autonomous SRE diagnosis for server #%d (%s=%.2f%% > %.2f%%)",
        payload.server_id,
        payload.metric_name,
        payload.current_value,
        payload.threshold_value,
    )

    report = await sre_agent.investigate(
        payload.model_dump(),
        db_session=db_session,
        ssh_executor=ssh_executor,
    )

    if persist:
        try:
            if db_session is not None:
                await _persist_report_to_db(db_session, payload, report)
            else:
                async with AsyncSessionLocal() as session:
                    await _persist_report_to_db(session, payload, report)
        except Exception as exc:
            logger.warning("Failed to persist SRE agent report to DB: %s", exc)

    return report


def schedule_sre_investigation(
    alert_payload: Union[AlertPayload, Alert, Dict[str, Any]],
    *,
    agent: Optional[AutonomousSREAgent] = None,
    persist: bool = True,
) -> asyncio.Task[Optional[IncidentReport]]:
    """
    Schedules `on_health_alert_triggered` as a non-blocking background asyncio task
    so threshold evaluation and webhook alerts never wait on LLM inference.
    """

    async def _runner() -> Optional[IncidentReport]:
        try:
            return await on_health_alert_triggered(alert_payload, agent=agent, persist=persist)
        except Exception:
            logger.exception("Background SRE agent investigation crashed unexpectedly")
            return None

    task = asyncio.create_task(_runner())
    _BACKGROUND_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_TASKS.discard)
    return task
