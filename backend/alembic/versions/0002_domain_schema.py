"""Domain schema: stores, products, inventory, sales, signals, forecasts, experiments.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-29
"""
from typing import Sequence, Union

from alembic import op
import geoalchemy2
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TIER_CHECK = "model_tier IN ('F0', 'F0+', 'F1', 'F2', 'F3')"


def upgrade() -> None:
    # Ensure PostGIS extension exists
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis;")

    # 1. stores
    op.create_table(
        "stores",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("name", sa.String(128), nullable=False, index=True),
        sa.Column("region", sa.String(64), nullable=False, index=True),
        sa.Column("address", sa.String(256), nullable=False),
        sa.Column("latitude", sa.Float, nullable=False),
        sa.Column("longitude", sa.Float, nullable=False),
        sa.Column(
            "location",
            geoalchemy2.types.Geography(geometry_type="POINT", srid=4326),
            nullable=False,
        ),
        sa.Column("is_synthetic", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    # 2. products
    op.create_table(
        "products",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("sku", sa.String(64), nullable=False, unique=True, index=True),
        sa.Column("name", sa.String(160), nullable=False, index=True),
        sa.Column("category", sa.String(64), nullable=False, index=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("unit_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("unit_cost", sa.Numeric(10, 2), nullable=False),
        sa.Column("demand_pattern", sa.String(32), nullable=False, server_default="regular"),
        sa.Column("is_synthetic", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    # 3. store_products
    op.create_table(
        "store_products",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "store_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("stores.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("current_stock", sa.Integer, nullable=False, server_default="0"),
        sa.Column("reorder_point", sa.Integer, nullable=False, server_default="10"),
        sa.Column("lead_time_days", sa.Integer, nullable=False, server_default="3"),
        sa.Column("pending_orders", sa.Integer, nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("is_synthetic", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("store_id", "product_id", name="uq_store_product"),
        sa.CheckConstraint("current_stock >= 0", name="chk_current_stock_nonneg"),
        sa.CheckConstraint("reorder_point >= 0", name="chk_reorder_point_nonneg"),
        sa.CheckConstraint("lead_time_days >= 1", name="chk_lead_time_pos"),
        sa.CheckConstraint("pending_orders >= 0", name="chk_pending_orders_nonneg"),
    )

    # 4. inventory_snapshots
    op.create_table(
        "inventory_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "store_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("stores.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("snapshot_date", sa.Date, nullable=False, index=True),
        sa.Column("closing_stock", sa.Integer, nullable=False),
        sa.Column("stock_out_flag", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("is_synthetic", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.UniqueConstraint("store_id", "product_id", "snapshot_date", name="uq_inv_snapshot_day"),
        sa.CheckConstraint("closing_stock >= 0", name="chk_closing_stock_nonneg"),
    )

    # 5. sales
    op.create_table(
        "sales",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "store_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("stores.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("sale_date", sa.Date, nullable=False, index=True),
        sa.Column("units_sold", sa.Integer, nullable=False),
        sa.Column("revenue", sa.Numeric(12, 2), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("is_promo", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("is_synthetic", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.UniqueConstraint("store_id", "product_id", "sale_date", name="uq_sales_store_prod_date"),
        sa.CheckConstraint("units_sold >= 0", name="chk_units_sold_nonneg"),
    )

    # 6. customer_events
    op.create_table(
        "customer_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "store_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("stores.id", ondelete="CASCADE"),
            nullable=True,
            index=True,
        ),
        sa.Column(
            "product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("session_id", sa.String(64), nullable=False, index=True),
        sa.Column("event_type", sa.String(32), nullable=False, index=True),
        sa.Column("event_date", sa.Date, nullable=False, index=True),
        sa.Column("is_bot_suspected", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("is_deduplicated", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("is_synthetic", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "event_type IN ('view', 'search', 'oos_search', 'notify_me', 'unavailable_pickup')",
            name="chk_customer_event_type",
        ),
    )

    # 7. restock_requests
    op.create_table(
        "restock_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "store_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("stores.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("session_id", sa.String(64), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="open"),
        sa.Column("is_synthetic", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('open', 'fulfilled', 'cancelled')",
            name="chk_restock_status",
        ),
    )

    # 8. forecasts
    op.create_table(
        "forecasts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "store_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("stores.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("model_tier", sa.String(8), nullable=False, index=True),
        sa.Column("model_name", sa.String(32), nullable=False, index=True),
        sa.Column("forecast_date", sa.Date, nullable=False, index=True),
        sa.Column("horizon_days", sa.Integer, nullable=False, server_default="7"),
        sa.Column("predicted_units", sa.Float, nullable=False),
        sa.Column("confidence_lower", sa.Float, nullable=True),
        sa.Column("confidence_upper", sa.Float, nullable=True),
        sa.Column("is_synthetic", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(TIER_CHECK, name="chk_forecast_model_tier"),
        sa.CheckConstraint("predicted_units >= 0", name="chk_predicted_units_nonneg"),
    )

    # 9. replenishment_recommendations
    op.create_table(
        "replenishment_recommendations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "store_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("stores.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("model_tier", sa.String(8), nullable=False),
        sa.Column("current_stock", sa.Integer, nullable=False),
        sa.Column("pending_orders", sa.Integer, nullable=False, server_default="0"),
        sa.Column("lead_time_days", sa.Integer, nullable=False),
        sa.Column("forecast_demand_lead_time", sa.Float, nullable=False),
        sa.Column("safety_stock", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("suggested_reorder_qty", sa.Integer, nullable=False),
        sa.Column("days_of_stock_remaining", sa.Float, nullable=True),
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="ok"),
        sa.Column("explanation", sa.Text, nullable=False),
        sa.Column("is_synthetic", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(TIER_CHECK, name="chk_replenishment_model_tier"),
        sa.CheckConstraint("suggested_reorder_qty >= 0", name="chk_reorder_qty_nonneg"),
    )

    # 10. model_experiments
    op.create_table(
        "model_experiments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("experiment_name", sa.String(128), nullable=False),
        sa.Column("model_tier", sa.String(8), nullable=False, index=True),
        sa.Column("model_name", sa.String(32), nullable=False, index=True),
        sa.Column("horizon_days", sa.Integer, nullable=False, server_default="7"),
        sa.Column("wape", sa.Float, nullable=False),
        sa.Column("mase", sa.Float, nullable=False),
        sa.Column("relative_wape_improvement", sa.Float, nullable=True),
        sa.Column("ci_lower", sa.Float, nullable=True),
        sa.Column("ci_upper", sa.Float, nullable=True),
        sa.Column("cv_scheme", sa.String(64), nullable=False, server_default="rolling_origin"),
        sa.Column("random_seed", sa.Integer, nullable=False, server_default="42"),
        sa.Column("n_series", sa.Integer, nullable=False, server_default="0"),
        sa.Column("n_folds", sa.Integer, nullable=False, server_default="0"),
        sa.Column("feature_importance_json", sa.Text, nullable=True),
        sa.Column("error_distribution_json", sa.Text, nullable=True),
        sa.Column("is_synthetic", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column(
            "evaluated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(TIER_CHECK, name="chk_experiment_model_tier"),
    )


def downgrade() -> None:
    op.drop_table("model_experiments")
    op.drop_table("replenishment_recommendations")
    op.drop_table("forecasts")
    op.drop_table("restock_requests")
    op.drop_table("customer_events")
    op.drop_table("sales")
    op.drop_table("inventory_snapshots")
    op.drop_table("store_products")
    op.drop_table("products")
    op.drop_table("stores")
