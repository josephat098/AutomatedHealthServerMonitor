import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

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


def _resolve_frontend_dist() -> Optional[Path]:
    """Resolves the built frontend dist directory when unified serving is enabled."""
    if not settings.SERVE_FRONTEND:
        return None
    raw_dir = Path(settings.FRONTEND_DIST_DIR)
    candidates = [raw_dir]
    if not raw_dir.is_absolute():
        backend_root = Path(__file__).resolve().parents[1]
        candidates.append(backend_root / raw_dir)
    for candidate in candidates:
        resolved = candidate.resolve()
        if (resolved / "index.html").is_file():
            return resolved
    return None


_FRONTEND_DIST = _resolve_frontend_dist()

if _FRONTEND_DIST is not None:
    logger.info("Serving built frontend SPA from %s", _FRONTEND_DIST)
    _assets_dir = _FRONTEND_DIST / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    async def serve_spa_root():
        return FileResponse(_FRONTEND_DIST / "index.html")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa_fallback(full_path: str):
        api_prefix = settings.API_V1_STR.lstrip("/")
        if full_path == api_prefix or full_path.startswith(f"{api_prefix}/") or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")

        requested = (_FRONTEND_DIST / full_path).resolve()
        if requested.is_relative_to(_FRONTEND_DIST) and requested.is_file():
            return FileResponse(requested)
        return FileResponse(_FRONTEND_DIST / "index.html")
else:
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
