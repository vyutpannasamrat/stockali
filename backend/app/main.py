"""
FastAPI application entry point.
"""
import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.api.v1 import router as api_v1_router

logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger(__name__)


from app.core.security import _require_signing_key
from app.streaming.scheduler import start_background_scheduler, stop_background_scheduler

_IS_PRODUCTION = settings.environment.lower() == "production"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("STOCKALI backend starting up...")
    logger.info(f"Environment: {settings.environment}")
    logger.info(f"Synthetic data mode: {settings.data_is_synthetic}")
    if _IS_PRODUCTION:
        _require_signing_key()
        if "sqlite" in settings.database_url.lower():
            raise RuntimeError("SQLite is not permitted in production; PostgreSQL/PostGIS is required.")
        if any(o == "*" for o in settings.cors_origins_list):
            raise RuntimeError("Wildcard CORS origin '*' is not permitted in production.")
    start_background_scheduler()
    yield
    await stop_background_scheduler()
    logger.info("STOCKALI backend shutting down...")


app = FastAPI(
    title="STOCKALI API",
    description=(
        "Demand-Aware Local Commerce & Retail Intelligence Platform.\n\n"
        "**Research Disclaimer:** All forecasting evaluations use synthetically "
        "generated data and do not constitute evidence of real-world business performance."
    ),
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None if _IS_PRODUCTION else "/docs",
    redoc_url=None if _IS_PRODUCTION else "/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_RATE_WINDOW_SEC = 60.0
_RATE_MAX_REQUESTS = 100


@app.middleware("http")
async def sliding_window_rate_limit(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/v1/auth/") or path == "/api/v1/signals/events":
        forwarded_for = request.headers.get("x-forwarded-for", "")
        client_ip = (
            forwarded_for.split(",")[0].strip()
            if forwarded_for
            else (request.client.host if request.client else "unknown")
        )
        bucket_key = f"{client_ip}:{path}"
        now = time.monotonic()
        dq = _RATE_BUCKETS[bucket_key]
        while dq and now - dq[0] > _RATE_WINDOW_SEC:
            dq.popleft()
        if len(dq) >= _RATE_MAX_REQUESTS:
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Try again shortly."})
        dq.append(now)
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if _IS_PRODUCTION:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response

app.include_router(api_v1_router, prefix="/api/v1")


@app.get("/", tags=["root"])
async def root():
    return {
        "service": "STOCKALI API",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/api/v1/health",
        "data_note": "[SYNTHETIC] All data is synthetically generated for research purposes.",
    }
