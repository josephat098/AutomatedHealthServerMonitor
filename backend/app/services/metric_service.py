"""
Metrics Recording and Processing Service
"""
from typing import List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.metric import ServerMetric


class MetricService:
    @staticmethod
    async def record_metrics(db: AsyncSession, metric: ServerMetric) -> ServerMetric:
        db.add(metric)
        await db.commit()
        await db.refresh(metric)
        return metric

    @staticmethod
    async def get_recent_metrics(db: AsyncSession, server_id: int, count: int = 50) -> List[ServerMetric]:
        query = (
            select(ServerMetric)
            .where(ServerMetric.server_id == server_id)
            .order_by(ServerMetric.created_at.desc())
            .limit(count)
        )
        result = await db.execute(query)
        return list(result.scalars().all())
