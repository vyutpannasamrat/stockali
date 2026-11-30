"""Add Indian geographic hierarchy, synthetic dataset provenance, and store/sale extensions.

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-30
"""
from alembic import op
import geoalchemy2
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "india_states",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(length=8), nullable=False, unique=True),
        sa.Column("name", sa.String(length=64), nullable=False, unique=True),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default="true"),
    )
    op.create_index("ix_india_states_code", "india_states", ["code"], unique=True)

    op.create_table(
        "india_districts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("state_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("india_states.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default="true"),
        sa.UniqueConstraint("state_id", "name", name="uq_india_district_state_name"),
    )
    op.create_index("ix_india_districts_state_id", "india_districts", ["state_id"], unique=False)

    op.create_table(
        "india_cities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("district_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("india_districts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("state_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("india_states.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("city_tier", sa.String(length=16), nullable=False, server_default="tier1"),
        sa.Column("centroid_lat", sa.Float(), nullable=False),
        sa.Column("centroid_lon", sa.Float(), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default="true"),
        sa.UniqueConstraint("district_id", "name", name="uq_india_city_district_name"),
    )
    op.create_index("ix_india_cities_district_id", "india_cities", ["district_id"], unique=False)
    op.create_index("ix_india_cities_state_id", "india_cities", ["state_id"], unique=False)
    op.create_index("ix_india_cities_name", "india_cities", ["name"], unique=False)

    op.create_table(
        "india_localities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("city_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("india_cities.id", ondelete="CASCADE"), nullable=False),
        sa.Column("district_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("india_districts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("pincode", sa.String(length=10), nullable=False),
        sa.Column("urban_density", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("centroid_lat", sa.Float(), nullable=False),
        sa.Column("centroid_lon", sa.Float(), nullable=False),
        sa.Column("centroid", geoalchemy2.types.Geography(geometry_type="POINT", srid=4326), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default="true"),
        sa.UniqueConstraint("city_id", "name", name="uq_india_locality_city_name"),
        sa.CheckConstraint("centroid_lat >= -90 AND centroid_lat <= 90", name="chk_locality_lat_valid"),
        sa.CheckConstraint("centroid_lon >= -180 AND centroid_lon <= 180", name="chk_locality_lon_valid"),
    )
    op.create_index("ix_india_localities_city_id", "india_localities", ["city_id"], unique=False)
    op.create_index("ix_india_localities_district_id", "india_localities", ["district_id"], unique=False)
    op.create_index("ix_india_localities_name", "india_localities", ["name"], unique=False)
    op.execute("CREATE INDEX IF NOT EXISTS ix_india_localities_centroid_gist ON india_localities USING GIST (centroid)")

    op.create_table(
        "synthetic_dataset_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("dataset_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("generator_version", sa.String(length=32), nullable=False),
        sa.Column("dataset_version", sa.String(length=32), nullable=False),
        sa.Column("scale", sa.String(length=16), nullable=False),
        sa.Column("random_seed", sa.Integer(), nullable=False),
        sa.Column("config_json", sa.Text(), nullable=False),
        sa.Column("summary_json", sa.Text(), nullable=True),
        sa.Column("synthetic_source", sa.String(length=64), nullable=False, server_default="stockali-india-ecosystem"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_synthetic_dataset_runs_dataset_id", "synthetic_dataset_runs", ["dataset_id"], unique=True)

    op.add_column("stores", sa.Column("locality_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("india_localities.id", ondelete="SET NULL"), nullable=True))
    op.add_column("stores", sa.Column("store_type", sa.String(length=48), nullable=False, server_default="kirana"))
    op.add_column("stores", sa.Column("operating_hours", sa.String(length=64), nullable=False, server_default="08:00-22:00"))
    op.add_column("stores", sa.Column("contact_phone", sa.String(length=32), nullable=True))
    op.add_column("stores", sa.Column("pickup_supported", sa.Boolean(), nullable=False, server_default="true"))
    op.add_column("stores", sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"))
    op.add_column("stores", sa.Column("dataset_version", sa.String(length=32), nullable=True))
    op.create_index("ix_stores_locality_id", "stores", ["locality_id"], unique=False)
    op.create_index("ix_stores_store_type", "stores", ["store_type"], unique=False)
    op.create_index("ix_stores_dataset_version", "stores", ["dataset_version"], unique=False)
    op.execute("CREATE INDEX IF NOT EXISTS ix_stores_location_gist ON stores USING GIST (location)")

    op.add_column("sales", sa.Column("transaction_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("sales", sa.Column("dataset_version", sa.String(length=32), nullable=True))
    op.create_index("ix_sales_transaction_id", "sales", ["transaction_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_sales_transaction_id", table_name="sales")
    op.drop_column("sales", "dataset_version")
    op.drop_column("sales", "transaction_id")

    op.drop_index("ix_stores_dataset_version", table_name="stores")
    op.drop_index("ix_stores_store_type", table_name="stores")
    op.drop_index("ix_stores_locality_id", table_name="stores")
    op.drop_column("stores", "dataset_version")
    op.drop_column("stores", "is_active")
    op.drop_column("stores", "pickup_supported")
    op.drop_column("stores", "contact_phone")
    op.drop_column("stores", "operating_hours")
    op.drop_column("stores", "store_type")
    op.drop_column("stores", "locality_id")

    op.drop_index("ix_synthetic_dataset_runs_dataset_id", table_name="synthetic_dataset_runs")
    op.drop_table("synthetic_dataset_runs")

    op.drop_index("ix_india_localities_name", table_name="india_localities")
    op.drop_index("ix_india_localities_district_id", table_name="india_localities")
    op.drop_index("ix_india_localities_city_id", table_name="india_localities")
    op.drop_table("india_localities")

    op.drop_index("ix_india_cities_name", table_name="india_cities")
    op.drop_index("ix_india_cities_state_id", table_name="india_cities")
    op.drop_index("ix_india_cities_district_id", table_name="india_cities")
    op.drop_table("india_cities")

    op.drop_index("ix_india_districts_state_id", table_name="india_districts")
    op.drop_table("india_districts")

    op.drop_index("ix_india_states_code", table_name="india_states")
    op.drop_table("india_states")
