"""API v1 router — aggregates all endpoint modules."""
from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.api.v1.auth import router as auth_router
from app.api.v1.stores import router as stores_router
from app.api.v1.products import router as products_router
from app.api.v1.inventory import router as inventory_router
from app.api.v1.sales import router as sales_router
from app.api.v1.signals import router as signals_router
from app.api.v1.forecasts import router as forecasts_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.observability import router as observability_router
from app.api.v1.graphs import router as graphs_router
from app.api.v1.customer import router as customer_router
from app.api.v1.retailer import router as retailer_router
from app.api.v1.admin import router as admin_router
from app.api.v1.datascience import router as ds_router

router = APIRouter()
router.include_router(health_router, tags=["health"])
router.include_router(auth_router, prefix="/auth", tags=["auth"])
router.include_router(stores_router, prefix="/stores", tags=["stores"])
router.include_router(products_router, prefix="/products", tags=["products"])
router.include_router(inventory_router, prefix="/inventory", tags=["inventory"])
router.include_router(sales_router, prefix="/sales", tags=["sales"])
router.include_router(signals_router, prefix="/signals", tags=["signals"])
router.include_router(forecasts_router, prefix="/forecasts", tags=["forecasts"])
router.include_router(analytics_router, prefix="/analytics", tags=["analytics"])
router.include_router(observability_router, prefix="/observability", tags=["observability"])
router.include_router(graphs_router, prefix="/graphs", tags=["graphs"])
router.include_router(customer_router, prefix="/customer", tags=["customer"])
router.include_router(retailer_router, prefix="/retailer", tags=["retailer"])
router.include_router(admin_router, prefix="/admin", tags=["admin"])
router.include_router(ds_router, prefix="/ds", tags=["datascience"])
