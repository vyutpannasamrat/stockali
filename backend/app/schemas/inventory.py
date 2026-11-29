"""Pydantic schemas for Inventory & StoreProduct."""
import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class StoreProductUpdate(BaseModel):
    current_stock: int = Field(..., ge=0)
    reorder_point: int | None = Field(default=None, ge=0)
    lead_time_days: int | None = Field(default=None, ge=1)
    pending_orders: int | None = Field(default=None, ge=0)


class StoreProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    store_id: uuid.UUID
    product_id: uuid.UUID
    store_name: str | None = None
    product_name: str | None = None
    sku: str | None = None
    category: str | None = None
    unit_price: Decimal | None = None
    current_stock: int
    reorder_point: int
    lead_time_days: int
    pending_orders: int
    is_active: bool
    is_synthetic: bool = True
    updated_at: datetime
    stock_status: str = "in_stock"
    data_note: str = "[SYNTHETIC]"


class InventorySnapshotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    store_id: uuid.UUID
    product_id: uuid.UUID
    snapshot_date: date
    closing_stock: int
    stock_out_flag: bool
    is_synthetic: bool = True
    data_note: str = "[SYNTHETIC]"
