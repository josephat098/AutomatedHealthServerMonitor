import os
from typing import List, Union
from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Central Application Configuration loaded from environment variables and .env file.
    Follows 12-factor application methodology.
    """
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

    # Application Information
    APP_NAME: str = "Automated Remote Server Health Monitor"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"

    # Security & Tokens
    SECRET_KEY: str = "dev-secret-key-change-in-production-super-long-entropy-string"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # Server Bindings
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    FRONTEND_URL: str = "http://localhost:5173"
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)

    # Database Configuration
    DATABASE_URL: str = "sqlite+aiosqlite:///./server_monitor_dev.db"
    SYNC_DATABASE_URL: str = "sqlite:///./server_monitor_dev.db"

    # Background Tasks & Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    # Remote SSH Monitoring Defaults
    DEFAULT_MONITORING_INTERVAL_SECONDS: int = 60
    SSH_CONNECTION_TIMEOUT_SECONDS: int = 10
    SSH_COMMAND_TIMEOUT_SECONDS: int = 15
    SSH_STRICT_HOST_KEY_CHECKING: bool = False
    SSH_KNOWN_HOSTS_FILE: str = "./secrets/known_hosts"

    # Alert Threshold Defaults
    THRESHOLD_CPU_WARNING: float = 75.0
    THRESHOLD_CPU_CRITICAL: float = 90.0
    THRESHOLD_MEMORY_WARNING: float = 80.0
    THRESHOLD_MEMORY_CRITICAL: float = 95.0
    THRESHOLD_DISK_WARNING: float = 80.0
    THRESHOLD_DISK_CRITICAL: float = 90.0
    ALERT_COOLDOWN_MINUTES: int = 15

    # Notification Services
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_DEFAULT_CHAT_ID: str = ""
    DISCORD_WEBHOOK_URL: str = ""

    # Initial Super Administrator Setup
    FIRST_SUPERADMIN_EMAIL: str = "admin@servermonitor.local"
    FIRST_SUPERADMIN_USERNAME: str = "superadmin"
    FIRST_SUPERADMIN_PASSWORD: str = "AdminSecurePassword123!"


settings = Settings()
