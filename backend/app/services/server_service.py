"""
Server Management Service
"""
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.server import Server, ServerStatus


class ServerService:
    @staticmethod
    async def get_all_active_servers(db: AsyncSession) -> List[Server]:
        result = await db.execute(select(Server).where(Server.is_active == True))
        return list(result.scalars().all())

    @staticmethod
    async def update_server_status(
        db: AsyncSession,
        server_id: int,
        status: ServerStatus,
        error_message: Optional[str] = None
    ) -> Optional[Server]:
        server = await db.get(Server, server_id)
        if server:
            server.status = status
            server.last_error = error_message
            await db.commit()
            await db.refresh(server)
        return server
