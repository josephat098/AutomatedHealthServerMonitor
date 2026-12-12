"""
Database seeding utilities for RBAC roles and initial Superadmin account.
Safe and idempotent: can be executed on application startup or via CLI:
    python -m app.database.seed
"""
import asyncio
import logging
from typing import Dict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.rbac import ROLE_DESCRIPTIONS
from app.core.security import get_password_hash
from app.database.session import AsyncSessionLocal
from app.models.user import Role, RoleEnum, User

logger = logging.getLogger("server_monitor.seed")


async def ensure_roles(session: AsyncSession) -> Dict[str, Role]:
    """Ensures all four RBAC roles exist in the database and returns them keyed by name."""
    roles_by_name: Dict[str, Role] = {}
    for role_enum, description in ROLE_DESCRIPTIONS.items():
        result = await session.execute(select(Role).where(Role.name == role_enum.value))
        role = result.scalars().first()
        if not role:
            role = Role(name=role_enum.value, description=description)
            session.add(role)
            await session.flush()
        roles_by_name[role_enum.value] = role
    await session.commit()
    return roles_by_name


async def seed_roles_and_superadmin(session: AsyncSession) -> None:
    """Idempotently seeds baseline RBAC roles and the initial Superadmin account."""
    roles_by_name = await ensure_roles(session)

    admin_check = await session.execute(
        select(User).where(
            (User.username == settings.FIRST_SUPERADMIN_USERNAME)
            | (User.email == settings.FIRST_SUPERADMIN_EMAIL)
        )
    )
    if not admin_check.scalars().first():
        super_role = roles_by_name.get(RoleEnum.SUPER_ADMIN.value)
        if super_role:
            superadmin = User(
                email=settings.FIRST_SUPERADMIN_EMAIL,
                username=settings.FIRST_SUPERADMIN_USERNAME,
                hashed_password=get_password_hash(settings.FIRST_SUPERADMIN_PASSWORD),
                full_name="Initial System Administrator",
                is_active=True,
                role_id=super_role.id,
            )
            session.add(superadmin)
            await session.commit()
            logger.info("Seeded initial Superadmin account: %s", settings.FIRST_SUPERADMIN_USERNAME)


async def _run_seed() -> None:
    async with AsyncSessionLocal() as session:
        await seed_roles_and_superadmin(session)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(_run_seed())
