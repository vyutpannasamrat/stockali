"""Phase 3 Retailer Operations: safety_stock, max_stock_level, batch_id on movements & category moq."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("store_products", sa.Column("safety_stock", sa.Integer(), nullable=False, server_default="5"))
    op.add_column("store_products", sa.Column("max_stock_level", sa.Integer(), nullable=True))
    op.create_check_constraint("chk_safety_stock_nonneg", "store_products", "safety_stock >= 0")
    op.create_check_constraint(
        "chk_max_stock_nonneg", "store_products", "max_stock_level IS NULL OR max_stock_level >= 0"
    )

    op.create_index("ix_stock_movements_batch_id", "stock_movements", ["batch_id"], unique=False)

    op.add_column("custom_restock_categories", sa.Column("moq", sa.Integer(), nullable=False, server_default="1"))
    op.create_check_constraint("chk_restock_cat_moq_pos", "custom_restock_categories", "moq >= 1")


def downgrade() -> None:
    op.drop_constraint("chk_restock_cat_moq_pos", "custom_restock_categories", type_="check")
    op.drop_column("custom_restock_categories", "moq")
    op.drop_index("ix_stock_movements_batch_id", table_name="stock_movements")
    op.drop_constraint("chk_max_stock_nonneg", "store_products", type_="check")
    op.drop_constraint("chk_safety_stock_nonneg", "store_products", type_="check")
    op.drop_column("store_products", "max_stock_level")
    op.drop_column("store_products", "safety_stock")
