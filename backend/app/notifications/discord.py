import httpx
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


class DiscordNotifier:
    """
    Sends rich embed alerts and recovery notifications via Discord Webhook.
    """

    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    async def send_embed(
        self,
        title: str,
        description: str,
        color: int = 15158332, # Red default for critical
        fields: Optional[list] = None
    ) -> bool:
        if not self.webhook_url:
            logger.warning("Discord webhook URL is not configured.")
            return False

        embed = {
            "title": title,
            "description": description,
            "color": color,
            "fields": fields or [],
            "footer": {"text": "Automated Remote Server Health Monitor"}
        }

        payload: Dict[str, Any] = {
            "embeds": [embed]
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(self.webhook_url, json=payload)
                response.raise_for_status()
                return True
        except Exception as exc:
            logger.error("Failed to send Discord webhook: %s", str(exc))
            return False
