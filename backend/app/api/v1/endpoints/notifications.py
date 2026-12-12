from typing import Literal
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.config import settings
from app.core.rbac import Permission
from app.database.session import get_db
from app.models.user import User
from app.notifications.discord import DiscordNotifier
from app.notifications.telegram import TelegramNotifier
from app.services.audit_service import AuditService

router = APIRouter()


class TestNotificationRequest(BaseModel):
    channel: Literal["telegram", "discord"]
    target: str = ""
    message: str = Field(
        default="Server Health Monitor test notification",
        min_length=1,
        max_length=1000,
    )


@router.get("", summary="Get notification preferences and channels")
async def get_notification_settings(
    _: User = Depends(require_permissions(Permission.NOTIFICATIONS_READ)),
):
    return {
        "telegram_enabled": bool(settings.TELEGRAM_BOT_TOKEN),
        "telegram_chat_configured": bool(settings.TELEGRAM_DEFAULT_CHAT_ID),
        "discord_enabled": bool(settings.DISCORD_WEBHOOK_URL),
        "channels": ["telegram", "discord"],
    }


@router.post("/test", summary="Send a test notification to Telegram or Discord")
async def send_test_notification(
    request: Request,
    payload: TestNotificationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.NOTIFICATIONS_TEST)),
):
    if payload.channel == "telegram":
        target_chat = payload.target.strip() or settings.TELEGRAM_DEFAULT_CHAT_ID
        if not settings.TELEGRAM_BOT_TOKEN or not target_chat:
            return {
                "success": False,
                "channel": "telegram",
                "message": "Configure TELEGRAM_BOT_TOKEN in .env and supply a Telegram Chat ID to dispatch live alerts.",
            }
        ok = await TelegramNotifier(settings.TELEGRAM_BOT_TOKEN, target_chat).send_message(payload.message)
        await AuditService.log_event(
            db,
            action="NOTIFICATION_TESTED",
            resource_type="notification",
            resource_id="telegram",
            user_id=current_user.id,
            ip_address=AuditService.extract_client_ip(request),
            details=f"Telegram test notification {'succeeded' if ok else 'failed'}",
        )
        await db.commit()
        return {
            "success": ok,
            "channel": "telegram",
            "message": "Telegram test notification sent." if ok else "Telegram API request failed.",
        }

    webhook_url = payload.target.strip() or settings.DISCORD_WEBHOOK_URL
    if not webhook_url:
        return {
            "success": False,
            "channel": "discord",
            "message": "Provide a Discord Webhook URL or configure DISCORD_WEBHOOK_URL in .env.",
        }
    ok = await DiscordNotifier(webhook_url).send_embed(
        title="Health Monitor Test Alert",
        description=payload.message,
        color=3447003,
    )
    await AuditService.log_event(
        db,
        action="NOTIFICATION_TESTED",
        resource_type="notification",
        resource_id="discord",
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=f"Discord webhook test notification {'succeeded' if ok else 'failed'}",
    )
    await db.commit()
    return {
        "success": ok,
        "channel": "discord",
        "message": "Discord webhook notification sent." if ok else "Discord webhook request failed.",
    }
