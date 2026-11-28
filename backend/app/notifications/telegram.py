import httpx
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """
    Sends structured alert and recovery messages via Telegram Bot API.
    """

    def __init__(self, bot_token: str, default_chat_id: Optional[str] = None):
        self.bot_token = bot_token
        self.default_chat_id = default_chat_id
        self.base_url = f"https://api.telegram.org/bot{bot_token}"

    async def send_message(self, text: str, chat_id: Optional[str] = None) -> bool:
        target_chat = chat_id or self.default_chat_id
        if not self.bot_token or not target_chat:
            logger.warning("Telegram bot token or chat ID is not configured.")
            return False

        url = f"{self.base_url}/sendMessage"
        payload = {
            "chat_id": target_chat,
            "text": text,
            "parse_mode": "Markdown",
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                return True
        except Exception as exc:
            logger.error("Failed to send Telegram notification: %s", str(exc))
            return False
