"""
FastAPI application entry point.
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.v1 import router as api_v1_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("STOCKALI backend starting up...")
    logger.info(f"Environment: {settings.environment}")
    logger.info(f"Synthetic data mode: {settings.data_is_synthetic}")
    yield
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
