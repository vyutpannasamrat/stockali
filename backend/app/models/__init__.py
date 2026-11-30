"""Export all ORM models for Alembic discovery."""
from app.models.user import User
from app.models.store import Store
from app.models.geography import (
    IndiaState,
    IndiaDistrict,
    IndiaCity,
    IndiaLocality,
    SyntheticDatasetRun,
)
from app.models.product import Product
from app.models.inventory import StoreProduct, InventorySnapshot
from app.models.sales import Sale
from app.models.customer_signal import CustomerEvent, RestockRequest
from app.models.forecast import Forecast, ReplenishmentRecommendation, ModelExperiment
from app.models.observability import (
    PipelineRun,
    DataQualityCheck,
    DeadLetterEvent,
    DataLineage,
    OutboxEvent,
)
from app.models.platform_v3 import (
    AuditLog,
    CustomerProfile,
    CustomRestockCategory,
    DiscountRecommendation,
    InventoryBatch,
    Notification,
    PickupRequest,
    PickupRequestItem,
    PlatformSetting,
    PriceRecord,
    RestockRecord,
    ShoppingList,
    ShoppingListItem,
    StockMovement,
    StoreHighlight,
    StoreStaff,
    StoreVerification,
    SupportRequest,
)

__all__ = [
    "User",
    "Store",
    "IndiaState",
    "IndiaDistrict",
    "IndiaCity",
    "IndiaLocality",
    "SyntheticDatasetRun",
    "Product",
    "StoreProduct",
    "InventorySnapshot",
    "Sale",
    "CustomerEvent",
    "RestockRequest",
    "Forecast",
    "ReplenishmentRecommendation",
    "ModelExperiment",
    "PipelineRun",
    "DataQualityCheck",
    "DeadLetterEvent",
    "DataLineage",
    "OutboxEvent",
]
