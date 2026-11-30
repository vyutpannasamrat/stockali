"""Indian Geographic Hierarchy & Synthetic Dataset Provenance ORM models."""
import uuid
from datetime import datetime

from geoalchemy2 import Geography
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class IndiaState(Base):
    __tablename__ = "india_states"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(8), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    districts = relationship("IndiaDistrict", back_populates="state", cascade="all, delete-orphan")


class IndiaDistrict(Base):
    __tablename__ = "india_districts"
    __table_args__ = (UniqueConstraint("state_id", "name", name="uq_india_district_state_name"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    state_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("india_states.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    state = relationship("IndiaState", back_populates="districts")
    cities = relationship("IndiaCity", back_populates="district", cascade="all, delete-orphan")


class IndiaCity(Base):
    __tablename__ = "india_cities"
    __table_args__ = (UniqueConstraint("district_id", "name", name="uq_india_city_district_name"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    district_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("india_districts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    state_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("india_states.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    city_tier: Mapped[str] = mapped_column(String(16), nullable=False, default="tier1")
    centroid_lat: Mapped[float] = mapped_column(Float, nullable=False)
    centroid_lon: Mapped[float] = mapped_column(Float, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    district = relationship("IndiaDistrict", back_populates="cities")
    localities = relationship("IndiaLocality", back_populates="city", cascade="all, delete-orphan")


class IndiaLocality(Base):
    __tablename__ = "india_localities"
    __table_args__ = (
        UniqueConstraint("city_id", "name", name="uq_india_locality_city_name"),
        CheckConstraint("centroid_lat >= -90 AND centroid_lat <= 90", name="chk_locality_lat_valid"),
        CheckConstraint("centroid_lon >= -180 AND centroid_lon <= 180", name="chk_locality_lon_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    city_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("india_cities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    district_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("india_districts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    pincode: Mapped[str] = mapped_column(String(10), nullable=False)
    urban_density: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    centroid_lat: Mapped[float] = mapped_column(Float, nullable=False)
    centroid_lon: Mapped[float] = mapped_column(Float, nullable=False)
    centroid: Mapped[object] = mapped_column(Geography(geometry_type="POINT", srid=4326), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    city = relationship("IndiaCity", back_populates="localities")


class SyntheticDatasetRun(Base):
    __tablename__ = "synthetic_dataset_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    dataset_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    generator_version: Mapped[str] = mapped_column(String(32), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(32), nullable=False)
    scale: Mapped[str] = mapped_column(String(16), nullable=False)
    random_seed: Mapped[int] = mapped_column(Integer, nullable=False)
    config_json: Mapped[str] = mapped_column(Text, nullable=False)
    summary_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    synthetic_source: Mapped[str] = mapped_column(
        String(64), nullable=False, default="stockali-india-ecosystem"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
