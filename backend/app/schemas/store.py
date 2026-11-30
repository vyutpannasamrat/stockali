"""Pydantic schemas for Store and Geospatial Discovery."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class StoreCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=128)
    region: str = Field(..., min_length=2, max_length=64)
    address: str = Field(..., min_length=4, max_length=256)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)


class StoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_id: uuid.UUID | None = None
    locality_id: uuid.UUID | None = None
    name: str
    region: str
    store_type: str = "kirana"
    address: str
    operating_hours: str = "08:00-22:00"
    contact_phone: str | None = None
    pickup_supported: bool = True
    is_active: bool = True
    dataset_version: str | None = None
    latitude: float
    longitude: float
    is_synthetic: bool = True
    created_at: datetime
    distance_km: float | None = None
    data_note: str = "[SYNTHETIC] Demo store coordinates and operational data."


class StoreGeoFeature(BaseModel):
    type: str = "Feature"
    geometry: dict
    properties: dict
