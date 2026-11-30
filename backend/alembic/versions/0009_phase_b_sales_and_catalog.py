"""Phase B: Drop same-day sale uniqueness constraint to allow multiple legitimate sales per day."""
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("uq_sales_store_prod_date", "sales", type_="unique")
    op.create_index("ix_sales_store_prod_date", "sales", ["store_id", "product_id", "sale_date"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_sales_store_prod_date", table_name="sales")
    op.create_unique_constraint("uq_sales_store_prod_date", "sales", ["store_id", "product_id", "sale_date"])
