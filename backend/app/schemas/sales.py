"""Pydantic schemas for Observed Sales & Customer Demand Signals."""
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


EventType = Literal["view", "search", "oos_search", "notify_me", "unavailable_pickup"]


class SaleCreate(BaseModel):
    store_id: uuid.UUID
    product_id: uuid.UUID
    sale_date: date
    units_sold: int = Field(..., ge=0)
    price: Decimal = Field(..., gt=0)
    is_promo: bool = False


class SaleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    store_id: uuid.UUID
    product_id: uuid.UUID
    sale_date: date
    units_sold: int  # Strictly observed sales, never merged with estimated demand
    revenue: Decimal
    price: Decimal
    is_promo: bool
    is_synthetic: bool = True
    data_note: str = "[SYNTHETIC] Observed sales record."


class CustomerEventCreate(BaseModel):
    store_id: uuid.UUID | None = None
    product_id: uuid.UUID
    session_id: str = Field(..., min_length=4, max_length=64)
    event_type: EventType
    event_date: date | None = None


class CustomerEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    store_id: uuid.UUID | None
    product_id: uuid.UUID
    session_id: str
    event_type: str
    event_date: date
    is_bot_suspected: bool
    is_deduplicated: bool
    is_synthetic: bool = True
    created_at: datetime
    data_note: str = "[SYNTHETIC] Estimated customer signal, not observed sales."


class RestockRequestCreate(BaseModel):
    store_id: uuid.UUID
    product_id: uuid.UUID
    session_id: str | None = None


class RestockRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    store_id: uuid.UUID
    product_id: uuid.UUID
    store_name: str | None = None
    product_name: str | None = None
    status: str
    is_synthetic: bool = True
    created_at: datetime
    data_note: str = "[SYNTHETIC]"
