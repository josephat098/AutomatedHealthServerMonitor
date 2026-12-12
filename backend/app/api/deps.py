"""
FastAPI Authentication and RBAC Dependencies
"""
from typing import Callable
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.rbac import Permission, has_any_role, has_permission
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.user import RoleEnum, User
from app.services.auth_service import AuthService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/login")
optional_oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login",
    auto_error=False,
)


def _credentials_exception(detail: str = "Could not validate credentials") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Validates Bearer JWT access token, verifies non-revocation & token_version,
    and returns the active authenticated User with eager-loaded Role.
    """
    try:
        payload = decode_access_token(token)
        sub = payload.get("sub")
        jti = payload.get("jti")
        token_version = payload.get("token_version")
        if not sub or not jti:
            raise _credentials_exception("Invalid token payload")
        user_id = int(sub)
    except (jwt.PyJWTError, TypeError, ValueError):
        raise _credentials_exception("Could not validate credentials")

    if await AuthService.is_token_revoked(db, jti):
        raise _credentials_exception("Token has been revoked")

    user = await AuthService.get_user_by_id(db, user_id)
    if not user:
        raise _credentials_exception("User not found")

    if token_version is not None and token_version != user.token_version:
        raise _credentials_exception("Session invalidated; please sign in again")

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account",
        )

    return user


def require_roles(*allowed_roles: RoleEnum) -> Callable:
    """Dependency factory enforcing membership in one of the specified RBAC roles."""

    async def _role_checker(current_user: User = Depends(get_current_user)) -> User:
        if not has_any_role(current_user.role_name, allowed_roles):
            allowed_str = ", ".join(r.value for r in allowed_roles)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required role(s): {allowed_str}",
            )
        return current_user

    return _role_checker


def require_permissions(*required_permissions: Permission) -> Callable:
    """Dependency factory enforcing all required RBAC permissions."""

    async def _permission_checker(current_user: User = Depends(get_current_user)) -> User:
        for perm in required_permissions:
            if not has_permission(current_user.role_name, perm):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Insufficient permissions: requires '{perm.value}'",
                )
        return current_user

    return _permission_checker
