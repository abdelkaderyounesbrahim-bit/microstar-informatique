"""Add promotional campaigns and product bundles."""
from alembic import op
import sqlalchemy as sa
revision = "da92c4b8f611"
down_revision = "c34a6f2b9d10"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("campaigns", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("title", sa.String(180), nullable=False), sa.Column("description", sa.Text(), nullable=False, server_default=""), sa.Column("banner_path", sa.String(260), nullable=False, server_default=""), sa.Column("starts_at", sa.DateTime()), sa.Column("ends_at", sa.DateTime()), sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()), sa.Column("created_at", sa.DateTime(), nullable=False))
    op.create_table("bundles", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("title", sa.String(180), nullable=False), sa.Column("description", sa.Text(), nullable=False, server_default=""), sa.Column("bundle_price", sa.Numeric(12,2), nullable=False), sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()), sa.Column("created_at", sa.DateTime(), nullable=False), sa.CheckConstraint("bundle_price >= 0", name="ck_bundle_price_nonnegative"))
    op.create_table("bundle_products", sa.Column("bundle_id", sa.Integer(), sa.ForeignKey("bundles.id", ondelete="CASCADE"), primary_key=True), sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), primary_key=True))
    op.create_index("ix_order_phone_created", "orders", ["phone", "created_at"])
    op.create_index("ix_product_price_active", "products", ["price", "is_active"])
    op.create_index("ix_product_created_active", "products", ["created_at", "is_active"])

def downgrade():
    op.drop_index("ix_product_created_active", table_name="products")
    op.drop_index("ix_product_price_active", table_name="products")
    op.drop_index("ix_order_phone_created", table_name="orders")
    op.drop_table("bundle_products"); op.drop_table("bundles"); op.drop_table("campaigns")
