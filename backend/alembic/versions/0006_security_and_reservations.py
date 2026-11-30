"""Phase 1 Security & Transactional Integrity: staff user link, reserved stock, pickup flags & price history."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "store_staff",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index("ix_store_staff_user_id", "store_staff", ["user_id"], unique=False)

    op.add_column(
        "store_products",
        sa.Column("reserved_stock", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_check_constraint("chk_reserved_stock_nonneg", "store_products", "reserved_stock >= 0")
    op.create_check_constraint("chk_reserved_lte_current", "store_products", "reserved_stock <= current_stock")

    op.add_column(
        "pickup_requests",
        sa.Column("stock_reserved", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "pickup_requests",
        sa.Column("stock_released", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )

    op.create_table(
        "price_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("store_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stores.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("selling_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("purchase_cost", sa.Numeric(10, 2), nullable=False),
        sa.Column("discount_pct", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("changed_by", sa.String(length=64), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_price_history_store_prod", "price_history", ["store_id", "product_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_price_history_store_prod", table_name="price_history")
    op.drop_table("price_history")
    op.drop_column("pickup_requests", "stock_released")
    op.drop_column("pickup_requests", "stock_reserved")
    op.drop_constraint("chk_reserved_lte_current", "store_products", type_="check")
    op.drop_constraint("chk_reserved_stock_nonneg", "store_products", type_="check")
    op.drop_column("store_products", "reserved_stock")
    op.drop_index("ix_store_staff_user_id", table_name="store_staff")
    op.drop_column("store_staff", "user_id")
