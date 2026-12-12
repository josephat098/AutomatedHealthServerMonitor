import enum
from datetime import datetime
from typing import Optional, List
from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class ServerStatus(str, enum.Enum):
    ONLINE = "online"
    OFFLINE = "offline"
    WARNING = "warning"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


class AuthType(str, enum.Enum):
    SSH_KEY = "ssh_key"
    PASSWORD = "password"


class ServerGroup(Base):
    __tablename__ = "server_groups"

    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    servers: Mapped[List["Server"]] = relationship("Server", back_populates="group")


class Server(Base):
    __tablename__ = "servers"

    name: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    hostname: Mapped[str] = mapped_column(String(255), nullable=False)
    ssh_port: Mapped[int] = mapped_column(Integer, default=22, nullable=False)
    ssh_username: Mapped[str] = mapped_column(String(64), nullable=False)
    auth_type: Mapped[AuthType] = mapped_column(
        Enum(
            AuthType,
            name="auth_type_enum",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        default=AuthType.SSH_KEY,
        nullable=False,
    )
    
    # Credentials are encrypted at rest; never exposed in API responses
    encrypted_credentials: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ssh_key_passphrase: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Metadata & Tags
    tags: Mapped[Optional[str]] = mapped_column(String(255), nullable=True) # Comma-separated tags
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    monitoring_interval: Mapped[int] = mapped_column(Integer, default=60, nullable=False)

    # Real-time Status Cache
    status: Mapped[ServerStatus] = mapped_column(
        Enum(
            ServerStatus,
            name="server_status_enum",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        default=ServerStatus.UNKNOWN,
        nullable=False,
    )
    last_check_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Group Relationship
    group_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("server_groups.id"), nullable=True)
    group: Mapped[Optional["ServerGroup"]] = relationship("ServerGroup", back_populates="servers")
