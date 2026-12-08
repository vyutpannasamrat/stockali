"""Pydantic schemas for User & Auth."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


UserRole = Literal["customer", "retailer", "admin"]


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=8, max_length=256)
    role: UserRole = "customer"
    business_name: str | None = Field(default=None, max_length=160)
    business_category: str | None = Field(default=None, max_length=64)
    gst_number: str | None = Field(default=None, max_length=32)
    contact_phone: str | None = Field(default=None, max_length=32)
    city: str | None = Field(default=None, max_length=64)

    @field_validator("password")
    @classmethod
    def validate_password_complexity(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one letter and one digit")
        return v


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    role: str
    retailer_status: str | None = None
    business_name: str | None = None
    business_category: str | None = None
    gst_number: str | None = None
    contact_phone: str | None = None
    city: str | None = None
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    retailer_status: str | None = None
    username: str
    user_id: uuid.UUID
