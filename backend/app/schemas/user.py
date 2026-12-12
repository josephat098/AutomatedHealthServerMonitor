from datetime import datetime
import re
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.rbac import get_permissions_for_role
from app.models.user import RoleEnum

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_email_address(value: str) -> str:
    cleaned = value.strip().lower()
    if not _EMAIL_PATTERN.match(cleaned) or len(cleaned) > 255:
        raise ValueError("Invalid email address format")
    return cleaned


class RoleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: Optional[str] = None
    permissions: List[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def populate_permissions(self) -> "RoleRead":
        if not self.permissions:
            self.permissions = get_permissions_for_role(self.name)
        return self


class UserBase(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    full_name: Optional[str] = Field(default=None, max_length=100)
    is_active: bool = True

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        return _validate_email_address(v)


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=72)
    role_id: Optional[int] = None
    role_name: Optional[RoleEnum] = None

    @model_validator(mode="after")
    def validate_role_reference(self) -> "UserCreate":
        if self.role_id is None and self.role_name is None:
            raise ValueError("Either role_id or role_name must be provided")
        return self


class UserUpdate(BaseModel):
    email: Optional[str] = Field(default=None, min_length=5, max_length=255)
    username: Optional[str] = Field(default=None, min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    full_name: Optional[str] = Field(default=None, max_length=100)
    is_active: Optional[bool] = None
    role_id: Optional[int] = None
    role_name: Optional[RoleEnum] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=72)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _validate_email_address(v)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    username: str
    full_name: Optional[str] = None
    is_active: bool = True
    role_id: int
    role: Optional[RoleRead] = None
    permissions: List[str] = Field(default_factory=list)
    last_login_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    @model_validator(mode="after")
    def populate_permissions(self) -> "UserRead":
        if not self.permissions and self.role:
            self.permissions = get_permissions_for_role(self.role.name)
        return self


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1, max_length=72)


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=72)
    new_password: str = Field(..., min_length=8, max_length=72)


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserRead


class TokenPayload(BaseModel):
    sub: Optional[str] = None
    token_type: Optional[str] = None
    jti: Optional[str] = None
    role: Optional[str] = None
    role_id: Optional[int] = None
    token_version: Optional[int] = None
    exp: Optional[int] = None
