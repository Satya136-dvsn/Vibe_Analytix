"""
app/main.py — FastAPI Application Entry Point
=============================================
Mounts all API routers, sets up CORS, exception handlers, and
the Prometheus metrics endpoint.

Routes registered here:
  /health            — liveness + dependency health check
  /api/v1/auth/...   — registration + login
  /api/v1/jobs/...   — job submission + status + results
  /api/v1/tenants/...— tenant account management
  /metrics           — Prometheus (if ENABLE_PROMETHEUS=true)
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi import HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi import Request
from fastapi.responses import JSONResponse
import time
import uuid

from app.config import settings
from app.logger import setup_logging, get_logger

logger = get_logger(__name__)


# ── Lifespan ─────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup + shutdown hooks."""
    setup_logging()
    logger.info("Starting VibeAnalytix MVP", version=settings.app_version)
    yield
    logger.info("Shutting down VibeAnalytix MVP")


# ── App instance ──────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="VibeAnalytix v2 — Public SaaS Codebase Understanding Engine",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)


# ── Exception handling ────────────────────────────────────────────────────────
@app.exception_handler(HTTPException)
async def http_exception_handler(_request, exc: HTTPException):
    """
    Preserve a stable API error envelope.

    If app.api.errors.api_error() raised the exception, `exc.detail` will already
    be the desired JSON shape.
    """
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

# ── CORS ─────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "https://vibeanalytix.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def structlog_middleware(request: Request, call_next):
    request_id = str(uuid.uuid4())
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(
        request_id=request_id,
        method=request.method,
        path=request.url.path,
        client_ip=request.client.host if request.client else None,
    )
    start_time = time.perf_counter()
    
    try:
        response = await call_next(request)
        process_time = time.perf_counter() - start_time
        logger.info("Request completed", status_code=response.status_code, duration_s=round(process_time, 4))
        response.headers["X-Request-ID"] = request_id
        return response
    except Exception as e:
        process_time = time.perf_counter() - start_time
        logger.exception("Request failed", duration_s=round(process_time, 4), error=str(e))
        raise

# ── Routers (registered here; implementation in app/api/) ────────────────────
# Import deferred to allow this module to be imported before sub-modules exist.
try:
    from app.api.health import router as health_router
    app.include_router(health_router)
except ImportError:
    pass  # health router created in Phase 10

try:
    from app.api.auth import router as auth_router
    app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
except ImportError:
    pass

try:
    from app.api.jobs import router as jobs_router
    app.include_router(jobs_router, prefix="/api/v1/jobs", tags=["jobs"])
except ImportError:
    pass

try:
    from app.api.projects import router as projects_router
    app.include_router(projects_router, prefix="/api/v1/projects", tags=["projects"])
except ImportError:
    pass

try:
    from app.api.tenants import router as tenants_router
    app.include_router(tenants_router, prefix="/api/v1/tenants", tags=["tenants"])
except ImportError:
    pass

# ── Prometheus metrics ────────────────────────────────────────────────────────
if settings.enable_prometheus:
    try:
        from prometheus_client import make_asgi_app
        metrics_app = make_asgi_app()
        app.mount("/metrics", metrics_app)
    except ImportError:
        pass  # prometheus-client not installed

# ── Root redirect ─────────────────────────────────────────────────────────────
@app.get("/", include_in_schema=False)
async def root():
    return {"service": settings.app_name, "version": settings.app_version, "docs": "/docs"}
