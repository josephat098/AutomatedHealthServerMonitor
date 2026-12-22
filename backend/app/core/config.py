from typing import List, Optional, Union
from urllib.parse import quote_plus
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Central Application Configuration loaded from environment variables and .env file.
    Follows 12-factor application methodology with PostgreSQL primary support and
    SQLite async fallback for standalone local development/testing.
    """

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application Information
    APP_NAME: str = "Automated Remote Server Health Monitor"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"

    # Security & Tokens
    SECRET_KEY: str = "dev-secret-key-change-in-production-super-long-entropy-string"
    CREDENTIAL_ENCRYPTION_KEY: Optional[str] = None
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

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
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            raw = v.strip()
            if not raw:
                return []
            if not raw.startswith("["):
                return [i.strip().rstrip("/") for i in raw.split(",") if i.strip()]
            return raw  # Let pydantic parse JSON array string
        if isinstance(v, list):
            return [str(i).strip().rstrip("/") for i in v if str(i).strip()]
        raise ValueError(v)

    # PostgreSQL Configuration Components
    USE_POSTGRES: bool = False
    POSTGRES_SERVER: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres_secure_password"
    POSTGRES_DB: str = "server_monitor_db"

    # Database Connection Strings (PostgreSQL primary; SQLite fallback in standalone dev)
    DATABASE_URL: str = "sqlite+aiosqlite:///./server_monitor_dev.db"
    SYNC_DATABASE_URL: str = "sqlite:///./server_monitor_dev.db"

    # Database Engine & Pool Settings
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_RECYCLE: int = 1800
    DB_POOL_PRE_PING: bool = True
    DB_ECHO: bool = False
    AUTO_CREATE_TABLES: bool = True

    @property
    def postgres_async_url(self) -> str:
        user = quote_plus(self.POSTGRES_USER)
        password = quote_plus(self.POSTGRES_PASSWORD)
        return (
            f"postgresql+asyncpg://{user}:{password}"
            f"@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def postgres_sync_url(self) -> str:
        user = quote_plus(self.POSTGRES_USER)
        password = quote_plus(self.POSTGRES_PASSWORD)
        return (
            f"postgresql+psycopg2://{user}:{password}"
            f"@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def database_dialect(self) -> str:
        if self.is_postgres:
            return "postgresql"
        if self.is_sqlite:
            return "sqlite"
        return self.DATABASE_URL.split(":", 1)[0]

    @model_validator(mode="after")
    def configure_database_urls(self) -> "Settings":
        default_sqlite_async = "sqlite+aiosqlite:///./server_monitor_dev.db"
        default_sqlite_sync = "sqlite:///./server_monitor_dev.db"

        # Normalize standard postgres:// or postgresql:// schemes to asyncpg
        if self.DATABASE_URL.startswith("postgres://"):
            self.DATABASE_URL = self.DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)
        elif self.DATABASE_URL.startswith("postgresql://"):
            self.DATABASE_URL = self.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)

        if self.SYNC_DATABASE_URL.startswith("postgres://"):
            self.SYNC_DATABASE_URL = self.SYNC_DATABASE_URL.replace("postgres://", "postgresql+psycopg2://", 1)
        elif self.SYNC_DATABASE_URL.startswith("postgresql://"):
            self.SYNC_DATABASE_URL = self.SYNC_DATABASE_URL.replace("postgresql://", "postgresql+psycopg2://", 1)

        # Build Postgres URLs from component variables when USE_POSTGRES=True and URL not explicitly set
        if self.USE_POSTGRES and self.DATABASE_URL == default_sqlite_async:
            self.DATABASE_URL = self.postgres_async_url

        # Keep SYNC_DATABASE_URL synchronized when only DATABASE_URL was overridden
        if self.DATABASE_URL.startswith("postgresql+asyncpg://") and self.SYNC_DATABASE_URL == default_sqlite_sync:
            self.SYNC_DATABASE_URL = self.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql+psycopg2://", 1)
        elif self.DATABASE_URL.startswith("sqlite+aiosqlite://") and self.SYNC_DATABASE_URL == default_sqlite_sync:
            self.SYNC_DATABASE_URL = self.DATABASE_URL.replace("sqlite+aiosqlite://", "sqlite://", 1)

        # Ensure FRONTEND_URL is always allowed by CORS when configured
        frontend_origin = self.FRONTEND_URL.strip().rstrip("/")
        normalized_origins = [o.strip().rstrip("/") for o in self.CORS_ORIGINS if o and o.strip()]
        if frontend_origin and frontend_origin not in normalized_origins and "*" not in normalized_origins:
            normalized_origins.append(frontend_origin)
        self.CORS_ORIGINS = normalized_origins

        return self

    # Unified Frontend Serving (single-container / standalone merged deployment)
    SERVE_FRONTEND: bool = False
    FRONTEND_DIST_DIR: str = "../frontend/dist"

    # Background Tasks & Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    # Remote SSH Monitoring Defaults
    DEFAULT_MONITORING_INTERVAL_SECONDS: int = 60
    ENABLE_BACKGROUND_POLLER: bool = True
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

    # AI System Assistant / Autonomous SRE Agent (OpenAI-compatible endpoint)
    SRE_LLM_ENABLED: bool = True
    SRE_LLM_BASE_URL: Optional[str] = None
    SRE_LLM_API_KEY: str = ""
    SRE_LLM_MODEL: str = "qwen2.5:7b-instruct"
    SRE_LLM_TIMEOUT_SECONDS: float = 60.0
    SRE_LLM_TEMPERATURE: float = 0.1
    SRE_MAX_STEPS: int = 5

    # Initial Super Administrator Setup
    FIRST_SUPERADMIN_EMAIL: str = "admin@servermonitor.local"
    FIRST_SUPERADMIN_USERNAME: str = "superadmin"
    FIRST_SUPERADMIN_PASSWORD: str = "AdminSecurePassword123!"


settings = Settings()
