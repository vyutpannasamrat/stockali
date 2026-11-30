"""Phase A Security & ML Isolation: user retailer_status/is_active, ML run_id/provenance/nullable metrics."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. User onboarding & active flag
    op.add_column("users", sa.Column("retailer_status", sa.String(length=32), nullable=True))
    op.add_column("users", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")))
    # Backfill existing retailer accounts as approved so seeded/legacy retailers remain operational
    op.execute("UPDATE users SET retailer_status = 'approved' WHERE role = 'retailer'")

    # 2. Backfill any orphaned stores without owner_id to the first retailer or admin if present
    op.execute(
        """
        UPDATE stores
        SET owner_id = (
            SELECT id FROM users WHERE role IN ('retailer', 'admin') ORDER BY CASE WHEN role = 'retailer' THEN 0 ELSE 1 END, created_at ASC LIMIT 1
        )
        WHERE owner_id IS NULL
          AND EXISTS (SELECT 1 FROM users WHERE role IN ('retailer', 'admin'))
        """
    )

    # 3. ML Experiment isolation, provenance & honest nullable metrics
    op.add_column("model_experiments", sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("model_experiments", sa.Column("store_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stores.id", ondelete="CASCADE"), nullable=True))
    op.add_column("model_experiments", sa.Column("dataset_version", sa.String(length=64), nullable=True))
    op.add_column("model_experiments", sa.Column("feature_version", sa.String(length=64), nullable=True))
    op.add_column("model_experiments", sa.Column("evaluation_status", sa.String(length=32), nullable=False, server_default="valid"))
    op.alter_column("model_experiments", "wape", existing_type=sa.Float(), nullable=True)
    op.alter_column("model_experiments", "mase", existing_type=sa.Float(), nullable=True)
    op.create_index("ix_model_experiments_run_id", "model_experiments", ["run_id"], unique=False)

    # 4. Forecast run scoping & origin
    op.add_column("forecasts", sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("forecasts", sa.Column("forecast_origin", sa.Date(), nullable=True))
    op.add_column("forecasts", sa.Column("model_version", sa.String(length=64), nullable=True))
    op.create_index("ix_forecasts_run_id", "forecasts", ["run_id"], unique=False)

    # 5. Replenishment recommendation run scoping & unavailable status
    op.add_column("replenishment_recommendations", sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("replenishment_recommendations", sa.Column("forecast_status", sa.String(length=32), nullable=False, server_default="available"))
    op.add_column("replenishment_recommendations", sa.Column("unavailable_reason", sa.String(length=256), nullable=True))
    op.alter_column("replenishment_recommendations", "forecast_demand_lead_time", existing_type=sa.Float(), nullable=True)
    op.create_index("ix_replenishment_run_id", "replenishment_recommendations", ["run_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_replenishment_run_id", table_name="replenishment_recommendations")
    op.execute("UPDATE replenishment_recommendations SET forecast_demand_lead_time = 0.0 WHERE forecast_demand_lead_time IS NULL")
    op.alter_column("replenishment_recommendations", "forecast_demand_lead_time", existing_type=sa.Float(), nullable=False)
    op.drop_column("replenishment_recommendations", "unavailable_reason")
    op.drop_column("replenishment_recommendations", "forecast_status")
    op.drop_column("replenishment_recommendations", "run_id")

    op.drop_index("ix_forecasts_run_id", table_name="forecasts")
    op.drop_column("forecasts", "model_version")
    op.drop_column("forecasts", "forecast_origin")
    op.drop_column("forecasts", "run_id")

    op.drop_index("ix_model_experiments_run_id", table_name="model_experiments")
    op.execute("UPDATE model_experiments SET mase = 0.0 WHERE mase IS NULL")
    op.execute("UPDATE model_experiments SET wape = 0.0 WHERE wape IS NULL")
    op.alter_column("model_experiments", "mase", existing_type=sa.Float(), nullable=False)
    op.alter_column("model_experiments", "wape", existing_type=sa.Float(), nullable=False)
    op.drop_column("model_experiments", "evaluation_status")
    op.drop_column("model_experiments", "feature_version")
    op.drop_column("model_experiments", "dataset_version")
    op.drop_column("model_experiments", "store_id")
    op.drop_column("model_experiments", "run_id")

    op.drop_column("users", "is_active")
    op.drop_column("users", "retailer_status")
