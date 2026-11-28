from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.core.config import settings
from app.core.security import get_password_hash
from app.database.session import init_db, AsyncSessionLocal
from app.models.user import Role, RoleEnum, User
from app.api.v1.router import api_router

logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("server_monitor")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup & Shutdown lifecycle manager.
    - Initialises DB schema
    - Seeds essential roles and initial superadmin user
    """
    logger.info("Initializing database schema...")
    await init_db()

    # Seed baseline roles and default super administrator if needed
    async with AsyncSessionLocal() as session:
        role_names = [
            (RoleEnum.SUPER_ADMIN, "Full unrestricted administrative access to all system resources"),
            (RoleEnum.ADMIN, "Server management, threshold configuration, and operator administration"),
            (RoleEnum.OPERATOR, "Incident acknowledgment, connection testing, and real-time monitoring"),
            (RoleEnum.VIEWER, "Read-only access to dashboards, reports, and server health status"),
        ]
        for role_enum, desc in role_names:
            existing = await session.execute(select(Role).where(Role.name == role_enum.value))
            if not existing.scalars().first():
                session.add(Role(name=role_enum.value, description=desc))
        await session.commit()

        # Seed initial Superadmin
        admin_check = await session.execute(
            select(User).where(User.username == settings.FIRST_SUPERADMIN_USERNAME)
        )
        if not admin_check.scalars().first():
            super_role = (await session.execute(
                select(Role).where(Role.name == RoleEnum.SUPER_ADMIN.value)
            )).scalars().first()

            if super_role:
                superadmin = User(
                    email=settings.FIRST_SUPERADMIN_EMAIL,
                    username=settings.FIRST_SUPERADMIN_USERNAME,
                    hashed_password=get_password_hash(settings.FIRST_SUPERADMIN_PASSWORD),
                    full_name="Initial System Administrator",
                    is_active=True,
                    role_id=super_role.id
                )
                session.add(superadmin)
                await session.commit()
                logger.info("Seeded initial Superadmin account: %s", settings.FIRST_SUPERADMIN_USERNAME)

    logger.info("Application startup completed successfully.")
    yield
    logger.info("Application shutting down...")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Automated Remote Server Health Monitor Backend API with Secure SSH, Metrics, and Alerts",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global Exception Handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled Exception on %s: %s", request.url, str(exc), exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please contact the administrator."},
    )

# Mount API Routers
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", tags=["Root"])
async def root():
    """
    Root endpoint confirming service identity and documentation links.
    """
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "online",
        "documentation": "/docs",
        "api_v1": f"{settings.API_V1_STR}/health"
    }
