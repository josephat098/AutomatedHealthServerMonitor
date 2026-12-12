from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, require_permissions
from app.core.rbac import Permission, can_manage_target_role, has_permission
from app.core.security import get_password_hash
from app.database.session import get_db
from app.models.user import Role, RoleEnum, User
from app.schemas.user import RoleRead, UserCreate, UserRead, UserUpdate
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService

router = APIRouter()


async def _resolve_role(
    db: AsyncSession,
    role_id: Optional[int],
    role_name: Optional[RoleEnum],
) -> Role:
    role: Optional[Role] = None
    if role_id is not None:
        role = await AuthService.get_role_by_id(db, role_id)
    elif role_name is not None:
        role = await AuthService.get_role_by_name(db, role_name.value)

    if not role:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Specified role does not exist",
        )
    return role


@router.get(
    "/roles",
    response_model=List[RoleRead],
    summary="List all RBAC roles and permissions",
)
async def list_roles(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.ROLES_READ)),
):
    roles = await AuthService.list_roles(db)
    return [RoleRead.model_validate(role) for role in roles]


@router.get(
    "",
    response_model=List[UserRead],
    summary="List system users",
)
async def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    role: Optional[RoleEnum] = None,
    is_active: Optional[bool] = None,
    search: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.USERS_READ)),
):
    query = select(User).options(selectinload(User.role))
    if role is not None:
        query = query.join(Role, User.role_id == Role.id).where(Role.name == role.value)
    if is_active is not None:
        query = query.where(User.is_active == is_active)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(
            (User.username.ilike(pattern))
            | (User.email.ilike(pattern))
            | (User.full_name.ilike(pattern))
        )

    query = query.order_by(User.id.asc()).offset(skip).limit(limit)
    result = await db.execute(query)
    users = result.scalars().all()
    return [UserRead.model_validate(u) for u in users]


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new user with an RBAC role",
)
async def create_user(
    request: Request,
    user_in: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.USERS_CREATE)),
):
    role = await _resolve_role(db, user_in.role_id, user_in.role_name)

    if not can_manage_target_role(current_user.role_name, role.name):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your role '{current_user.role_name}' cannot create users with role '{role.name}'",
        )

    if await AuthService.get_user_by_email(db, user_in.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )
    if await AuthService.get_user_by_username(db, user_in.username):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this username already exists",
        )

    new_user = await AuthService.create_user(db, user_in, role)
    await AuditService.log_event(
        db,
        action="USER_CREATED",
        resource_type="user",
        resource_id=str(new_user.id),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=f"Created user '{new_user.username}' with role '{role.name}'",
    )
    await db.commit()
    return UserRead.model_validate(new_user)


@router.get(
    "/{user_id}",
    response_model=UserRead,
    summary="Get user details by ID",
)
async def get_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if user_id != current_user.id and not has_permission(
        current_user.role_name, Permission.USERS_READ
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to view other users",
        )

    user = await AuthService.get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return UserRead.model_validate(user)


@router.put(
    "/{user_id}",
    response_model=UserRead,
    summary="Update user profile, role assignment, or active status",
)
async def update_user(
    user_id: int,
    request: Request,
    user_in: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.USERS_UPDATE)),
):
    target_user = await AuthService.get_user_by_id(db, user_id)
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if not can_manage_target_role(current_user.role_name, target_user.role_name):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your role '{current_user.role_name}' cannot modify user with role '{target_user.role_name}'",
        )

    invalidate_tokens = False

    if user_in.email is not None and user_in.email != target_user.email:
        existing_email = await AuthService.get_user_by_email(db, user_in.email)
        if existing_email and existing_email.id != target_user.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email is already in use",
            )
        target_user.email = user_in.email

    if user_in.username is not None and user_in.username != target_user.username:
        existing_username = await AuthService.get_user_by_username(db, user_in.username)
        if existing_username and existing_username.id != target_user.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username is already in use",
            )
        target_user.username = user_in.username

    if user_in.full_name is not None:
        target_user.full_name = user_in.full_name

    # Role reassignment checks
    new_role: Optional[Role] = None
    if user_in.role_id is not None or user_in.role_name is not None:
        new_role = await _resolve_role(db, user_in.role_id, user_in.role_name)
        if not can_manage_target_role(current_user.role_name, new_role.name):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Your role '{current_user.role_name}' cannot assign role '{new_role.name}'",
            )
        if (
            target_user.role_name == RoleEnum.SUPER_ADMIN.value
            and new_role.name != RoleEnum.SUPER_ADMIN.value
            and target_user.is_active
        ):
            if await AuthService.count_active_superadmins(db) <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot demote the last active Superadmin account",
                )
        if new_role.id != target_user.role_id:
            target_user.role_id = new_role.id
            target_user.role = new_role
            invalidate_tokens = True

    # Activation status checks
    if user_in.is_active is not None and user_in.is_active != target_user.is_active:
        if target_user.id == current_user.id and not user_in.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot deactivate your own account",
            )
        if (
            not user_in.is_active
            and target_user.role_name == RoleEnum.SUPER_ADMIN.value
            and await AuthService.count_active_superadmins(db) <= 1
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot deactivate the last active Superadmin account",
            )
        target_user.is_active = user_in.is_active
        if not user_in.is_active:
            invalidate_tokens = True

    if user_in.password is not None:
        target_user.hashed_password = get_password_hash(user_in.password)
        invalidate_tokens = True

    if invalidate_tokens:
        target_user.token_version += 1

    await db.flush()
    refreshed = await AuthService.get_user_by_id(db, target_user.id)

    await AuditService.log_event(
        db,
        action="USER_UPDATED",
        resource_type="user",
        resource_id=str(target_user.id),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=f"Updated user '{target_user.username}' (role='{refreshed.role_name if refreshed else ''}', active={target_user.is_active})",
    )
    await db.commit()
    return UserRead.model_validate(refreshed)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a user account",
)
async def delete_user(
    user_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.USERS_DELETE)),
):
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own account",
        )

    target_user = await AuthService.get_user_by_id(db, user_id)
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if not can_manage_target_role(current_user.role_name, target_user.role_name):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your role '{current_user.role_name}' cannot delete user with role '{target_user.role_name}'",
        )

    if (
        target_user.role_name == RoleEnum.SUPER_ADMIN.value
        and target_user.is_active
        and await AuthService.count_active_superadmins(db) <= 1
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete the last active Superadmin account",
        )

    username = target_user.username
    await db.delete(target_user)
    await AuditService.log_event(
        db,
        action="USER_DELETED",
        resource_type="user",
        resource_id=str(user_id),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=f"Deleted user '{username}'",
    )
    await db.commit()
    return None
