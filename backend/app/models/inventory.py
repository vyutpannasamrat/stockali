"""Inventory ORM models: StoreProduct and InventorySnapshot."""
import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class StoreProduct(Base):
    __tablename__ = "store_products"
    __table_args__ = (
        UniqueConstraint("store_id", "product_id", name="uq_store_product"),
        CheckConstraint("current_stock >= 0", name="chk_current_stock_nonneg"),
        CheckConstraint("reorder_point >= 0", name="chk_reorder_point_nonneg"),
        CheckConstraint("lead_time_days >= 1", name="chk_lead_time_pos"),
        CheckConstraint("pending_orders >= 0", name="chk_pending_orders_nonneg"),
        CheckConstraint("reserved_stock >= 0", name="chk_reserved_stock_nonneg"),
        CheckConstraint("reserved_stock <= current_stock", name="chk_reserved_lte_current"),
        CheckConstraint("safety_stock >= 0", name="chk_safety_stock_nonneg"),
        CheckConstraint("max_stock_level IS NULL OR max_stock_level >= 0", name="chk_max_stock_nonneg"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    store_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    current_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reserved_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reorder_point: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    safety_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    max_stock_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    pending_orders: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    store = relationship("Store", back_populates="store_products")
    product = relationship("Product", back_populates="store_products")


class InventorySnapshot(Base):
    __tablename__ = "inventory_snapshots"
    __table_args__ = (
        UniqueConstraint("store_id", "product_id", "snapshot_date", name="uq_inv_snapshot_day"),
        CheckConstraint("closing_stock >= 0", name="chk_closing_stock_nonneg"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    store_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    closing_stock: Mapped[int] = mapped_column(Integer, nullable=False)
    stock_out_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
