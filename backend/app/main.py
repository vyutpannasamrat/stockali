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

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


from app.streaming.scheduler import start_background_scheduler, stop_background_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("STOCKALI backend starting up...")
    logger.info(f"Environment: {settings.environment}")
    logger.info(f"Synthetic data mode: {settings.data_is_synthetic}")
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
    docs_url="/docs",
    redoc_url="/redoc",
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
        client_ip = request.client.host if request.client else "unknown"
        bucket_key = f"{client_ip}:{path}"
        now = time.monotonic()
        dq = _RATE_BUCKETS[bucket_key]
        while dq and now - dq[0] > _RATE_WINDOW_SEC:
            dq.popleft()
        if len(dq) >= _RATE_MAX_REQUESTS:
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Try again shortly."})
        dq.append(now)
    return await call_next(request)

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
