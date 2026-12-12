"""
Authentication, Token Lifecycle, and User Management Service
"""
from datetime import datetime, timezone
from typing import List, Optional, Tuple
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import (
    create_access_token,
    create_refresh_token,
    get_password_hash,
    verify_password,
)
from app.models.user import RevokedToken, Role, RoleEnum, User
from app.schemas.user import UserCreate


class AuthService:
    @staticmethod
    async def get_user_by_id(db: AsyncSession, user_id: int) -> Optional[User]:
        result = await db.execute(
            select(User).options(selectinload(User.role)).where(User.id == user_id)
        )
        return result.scalars().first()

    @staticmethod
    async def get_user_by_email(db: AsyncSession, email: str) -> Optional[User]:
        result = await db.execute(
            select(User).options(selectinload(User.role)).where(User.email == email)
        )
        return result.scalars().first()

    @staticmethod
    async def get_user_by_username(db: AsyncSession, username: str) -> Optional[User]:
        result = await db.execute(
            select(User).options(selectinload(User.role)).where(User.username == username)
        )
        return result.scalars().first()

    @staticmethod
    async def get_user_by_identifier(db: AsyncSession, identifier: str) -> Optional[User]:
        result = await db.execute(
            select(User)
            .options(selectinload(User.role))
            .where((User.username == identifier) | (User.email == identifier))
        )
        return result.scalars().first()

    @staticmethod
    async def get_role_by_id(db: AsyncSession, role_id: int) -> Optional[Role]:
        result = await db.execute(select(Role).where(Role.id == role_id))
        return result.scalars().first()

    @staticmethod
    async def get_role_by_name(db: AsyncSession, role_name: str) -> Optional[Role]:
        result = await db.execute(select(Role).where(Role.name == role_name))
        return result.scalars().first()

    @staticmethod
    async def list_roles(db: AsyncSession) -> List[Role]:
        result = await db.execute(select(Role).order_by(Role.id.asc()))
        return list(result.scalars().all())

    @staticmethod
    async def authenticate_user(
        db: AsyncSession, identifier: str, password: str
    ) -> Optional[User]:
        user = await AuthService.get_user_by_identifier(db, identifier)
        if not user or not verify_password(password, user.hashed_password):
            return None
        return user

    @staticmethod
    def issue_token_pair(user: User) -> Tuple[str, str]:
        claims = {
            "role_id": user.role_id,
            "role": user.role_name,
            "token_version": user.token_version,
        }
        access_token = create_access_token(subject=user.id, extra_claims=claims)
        refresh_token = create_refresh_token(
            subject=user.id,
            extra_claims={"token_version": user.token_version},
        )
        return access_token, refresh_token

    @staticmethod
    async def is_token_revoked(db: AsyncSession, jti: str) -> bool:
        result = await db.execute(select(RevokedToken.id).where(RevokedToken.jti == jti))
        return result.scalar() is not None

    @staticmethod
    async def revoke_token(db: AsyncSession, payload: dict) -> None:
        jti = payload.get("jti")
        if not jti:
            return
        if await AuthService.is_token_revoked(db, jti):
            return

        exp_raw = payload.get("exp")
        if isinstance(exp_raw, (int, float)):
            expires_at = datetime.fromtimestamp(exp_raw, tz=timezone.utc)
        else:
            expires_at = datetime.now(timezone.utc)

        sub_raw = payload.get("sub")
        user_id: Optional[int] = None
        if sub_raw is not None:
            try:
                user_id = int(sub_raw)
            except (TypeError, ValueError):
                user_id = None

        revoked = RevokedToken(
            jti=jti,
            token_type=str(payload.get("token_type", "unknown")),
            user_id=user_id,
            expires_at=expires_at,
        )
        db.add(revoked)
        await db.flush()

    @staticmethod
    async def create_user(db: AsyncSession, user_in: UserCreate, role: Role) -> User:
        user = User(
            email=user_in.email,
            username=user_in.username,
            hashed_password=get_password_hash(user_in.password),
            full_name=user_in.full_name,
            is_active=user_in.is_active,
            role_id=role.id,
        )
        db.add(user)
        await db.flush()
        await db.refresh(user)
        return await AuthService.get_user_by_id(db, user.id)  # type: ignore[return-value]

    @staticmethod
    async def count_active_superadmins(db: AsyncSession) -> int:
        query = (
            select(func.count(User.id))
            .join(Role, User.role_id == Role.id)
            .where(User.is_active == True, Role.name == RoleEnum.SUPER_ADMIN.value)  # noqa: E712
        )
        return await db.scalar(query) or 0
