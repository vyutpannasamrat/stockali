"""Add P0/P1 business onboarding, store-specific product scoping, pickup expiry, batch clearance, and storage capacity fields.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-08
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("business_name", sa.String(length=160), nullable=True))
    op.add_column("users", sa.Column("business_category", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("gst_number", sa.String(length=32), nullable=True))
    op.add_column("users", sa.Column("contact_phone", sa.String(length=32), nullable=True))
    op.add_column("users", sa.Column("city", sa.String(length=64), nullable=True))

    op.add_column(
        "products",
        sa.Column(
            "owner_store_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("stores.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "products",
        sa.Column("is_store_specific", sa.Boolean(), nullable=False, server_default="false"),
    )
    op.create_index("ix_products_owner_store_id", "products", ["owner_store_id"])

    op.add_column(
        "pickup_requests",
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_pickup_requests_expires_at", "pickup_requests", ["expires_at"])

    op.add_column("inventory_batches", sa.Column("initial_quantity", sa.Integer(), nullable=True))
    op.add_column(
        "inventory_batches",
        sa.Column("cleared_quantity", sa.Integer(), nullable=False, server_default="0"),
    )

    op.add_column("custom_restock_categories", sa.Column("max_storage_capacity", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("custom_restock_categories", "max_storage_capacity")
    op.drop_column("inventory_batches", "cleared_quantity")
    op.drop_column("inventory_batches", "initial_quantity")
    op.drop_index("ix_pickup_requests_expires_at", table_name="pickup_requests")
    op.drop_column("pickup_requests", "expires_at")
    op.drop_index("ix_products_owner_store_id", table_name="products")
    op.drop_column("products", "is_store_specific")
    op.drop_column("products", "owner_store_id")
    op.drop_column("users", "city")
    op.drop_column("users", "contact_phone")
    op.drop_column("users", "gst_number")
    op.drop_column("users", "business_category")
    op.drop_column("users", "business_name")
