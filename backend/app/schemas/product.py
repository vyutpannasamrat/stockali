"""Pydantic schemas for Product."""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


DemandPattern = Literal["regular", "fast", "slow", "intermittent", "seasonal"]


class ProductCreate(BaseModel):
    sku: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=160)
    category: str = Field(..., min_length=2, max_length=64)
    description: str | None = None
    unit_price: Decimal = Field(..., gt=0)
    unit_cost: Decimal = Field(..., ge=0)
    demand_pattern: DemandPattern = "regular"
    store_id: uuid.UUID | None = None


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sku: str
    name: str
    category: str
    description: str | None = None
    unit_price: Decimal
    unit_cost: Decimal
    demand_pattern: str
    owner_store_id: uuid.UUID | None = None
    is_store_specific: bool = False
    is_synthetic: bool = True
    created_at: datetime
    data_note: str = "[SYNTHETIC] Product catalog record."
