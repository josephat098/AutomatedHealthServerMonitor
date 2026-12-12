from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_current_user,
    oauth2_scheme,
    optional_oauth2_scheme,
)
from app.core.config import settings
from app.core.security import (
    decode_access_token,
    decode_refresh_token,
    get_password_hash,
    verify_password,
)
from app.database.session import get_db
from app.models.user import User
from app.schemas.user import (
    LoginRequest,
    LogoutRequest,
    PasswordChangeRequest,
    RefreshTokenRequest,
    Token,
    UserRead,
)
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService

router = APIRouter()


async def _perform_login(
    identifier: str,
    password: str,
    request: Request,
    db: AsyncSession,
) -> Token:
    client_ip = AuditService.extract_client_ip(request)
    user = await AuthService.authenticate_user(db, identifier, password)

    if not user:
        await AuditService.log_event(
            db,
            action="AUTH_LOGIN_FAILED",
            resource_type="auth",
            ip_address=client_ip,
            details=f"Invalid credentials for identifier '{identifier}'",
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username/email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        await AuditService.log_event(
            db,
            action="AUTH_LOGIN_BLOCKED_INACTIVE",
            resource_type="user",
            resource_id=str(user.id),
            user_id=user.id,
            ip_address=client_ip,
            details="Login attempted for inactive account",
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account",
        )

    user.last_login_at = datetime.now(timezone.utc)
    access_token, refresh_token = AuthService.issue_token_pair(user)

    await AuditService.log_event(
        db,
        action="AUTH_LOGIN_SUCCESS",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
        ip_address=client_ip,
        details=f"User '{user.username}' authenticated via JWT",
    )
    await db.commit()
    await db.refresh(user)

    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserRead.model_validate(user),
    )


@router.post("/login", response_model=Token, summary="User Authentication (OAuth2 Form)")
async def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """
    Authenticates a user with username or email and password (OAuth2 password flow),
    returning signed JWT access and refresh tokens.
    """
    return await _perform_login(form_data.username, form_data.password, request, db)


@router.post("/login/json", response_model=Token, summary="User Authentication (JSON)")
async def login_json(
    request: Request,
    credentials: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Authenticates a user using a JSON payload and returns signed JWT access and refresh tokens.
    """
    return await _perform_login(credentials.username, credentials.password, request, db)


@router.post("/refresh", response_model=Token, summary="Refresh JWT Access Token")
async def refresh_access_token(
    request: Request,
    payload_in: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Validates a refresh token, rotates it by revoking the consumed refresh token,
    and issues a new access/refresh token pair.
    """
    try:
        payload = decode_refresh_token(payload_in.refresh_token)
        sub = payload.get("sub")
        jti = payload.get("jti")
        token_version = payload.get("token_version")
        if not sub or not jti:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token payload",
            )
        user_id = int(sub)
    except (jwt.PyJWTError, TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if await AuthService.is_token_revoked(db, jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = await AuthService.get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )
    if token_version is not None and token_version != user.token_version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session invalidated; please sign in again",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account",
        )

    await AuthService.revoke_token(db, payload)
    access_token, refresh_token = AuthService.issue_token_pair(user)

    await AuditService.log_event(
        db,
        action="AUTH_TOKEN_REFRESHED",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
        ip_address=AuditService.extract_client_ip(request),
        details="Rotated JWT refresh token",
    )
    await db.commit()

    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserRead.model_validate(user),
    )


@router.get("/me", response_model=UserRead, summary="Current Authenticated User Profile")
async def get_current_user_profile(
    current_user: User = Depends(get_current_user),
):
    """Retrieves the currently authenticated user's profile, assigned role, and permissions."""
    return UserRead.model_validate(current_user)


@router.post("/change-password", summary="Change Authenticated User Password")
async def change_password(
    request: Request,
    payload_in: PasswordChangeRequest,
    token: str = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Changes the current user's password and invalidates all previously issued tokens.
    """
    if not verify_password(payload_in.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    if payload_in.current_password == payload_in.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from current password",
        )

    current_user.hashed_password = get_password_hash(payload_in.new_password)
    current_user.token_version += 1

    try:
        access_payload = decode_access_token(token)
        await AuthService.revoke_token(db, access_payload)
    except jwt.PyJWTError:
        pass

    await AuditService.log_event(
        db,
        action="AUTH_PASSWORD_CHANGED",
        resource_type="user",
        resource_id=str(current_user.id),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details="User updated password and rotated token_version",
    )
    await db.commit()

    return {"message": "Password changed successfully. Please sign in again."}


@router.post("/logout", summary="User Logout & Token Revocation")
async def logout(
    request: Request,
    body: Optional[LogoutRequest] = Body(default=None),
    token: Optional[str] = Depends(optional_oauth2_scheme),
    db: AsyncSession = Depends(get_db),
):
    """
    Revokes the current access token and optional refresh token server-side.
    """
    user_id: Optional[int] = None

    if token:
        try:
            access_payload = decode_access_token(token)
            await AuthService.revoke_token(db, access_payload)
            if access_payload.get("sub"):
                user_id = int(access_payload["sub"])
        except (jwt.PyJWTError, TypeError, ValueError):
            pass

    if body and body.refresh_token:
        try:
            refresh_payload = decode_refresh_token(body.refresh_token)
            await AuthService.revoke_token(db, refresh_payload)
            if user_id is None and refresh_payload.get("sub"):
                user_id = int(refresh_payload["sub"])
        except (jwt.PyJWTError, TypeError, ValueError):
            pass

    if user_id is not None:
        await AuditService.log_event(
            db,
            action="AUTH_LOGOUT",
            resource_type="user",
            resource_id=str(user_id),
            user_id=user_id,
            ip_address=AuditService.extract_client_ip(request),
            details="Session terminated and tokens revoked",
        )

    await db.commit()
    return {"message": "Successfully logged out"}
