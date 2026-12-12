import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.database.seed import seed_roles_and_superadmin
from app.database.session import init_db, AsyncSessionLocal
from app.api.v1.router import api_router
from app.services.metric_service import MetricService
from app.services.server_service import ServerService

logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("server_monitor")


async def _background_polling_loop() -> None:
    """Lightweight in-process polling loop for active servers when Celery is omitted."""
    while True:
        try:
            await asyncio.sleep(15)
            async with AsyncSessionLocal() as session:
                servers = await ServerService.get_all_active_servers(session)
                now = datetime.now(timezone.utc)
                for server in servers:
                    if not server.encrypted_credentials:
                        continue
                    last_check = server.last_check_at
                    if last_check is not None:
                        if last_check.tzinfo is None:
                            last_check = last_check.replace(tzinfo=timezone.utc)
                        if (now - last_check).total_seconds() < server.monitoring_interval:
                            continue
                    await MetricService.poll_server(session, server, simulate=False)
                await session.commit()
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.warning("Background polling sweep failed: %s", str(exc))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup & Shutdown lifecycle manager.
    - Initialises DB schema when AUTO_CREATE_TABLES=True
    - Seeds essential RBAC roles and initial superadmin user idempotently
    """
    if settings.AUTO_CREATE_TABLES:
        logger.info("Initializing database schema (AUTO_CREATE_TABLES=True)...")
        await init_db()

    async with AsyncSessionLocal() as session:
        await seed_roles_and_superadmin(session)

    poller_task = None
    if settings.ENABLE_BACKGROUND_POLLER:
        poller_task = asyncio.create_task(_background_polling_loop())
        logger.info("In-process background server poller started.")

    logger.info("Application startup completed successfully.")
    yield
    if poller_task is not None:
        poller_task.cancel()
        try:
            await poller_task
        except asyncio.CancelledError:
            pass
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
