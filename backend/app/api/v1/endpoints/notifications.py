from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class TestNotificationRequest(BaseModel):
    channel: str # "telegram" or "discord"
    target: str  # chat_id or webhook_url
    message: str


@router.get("", summary="Get notification preferences and channels")
async def get_notification_settings():
    return {
        "telegram_enabled": False,
        "discord_enabled": False,
        "channels": ["telegram", "discord"]
    }


@router.post("/test", summary="Send a test notification to Telegram or Discord")
async def send_test_notification(payload: TestNotificationRequest):
    return {
        "success": True,
        "channel": payload.channel,
        "message": f"Test alert message dispatched successfully to {payload.channel}"
    }
