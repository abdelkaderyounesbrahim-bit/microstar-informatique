"""Add campaign product membership, bundle cover images and Arabic/Latin names."""
from alembic import op
import sqlalchemy as sa

revision = "b7c4a2d91e60"
down_revision = "f1a3c9d2b7e4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("products") as batch_op:
        batch_op.add_column(sa.Column("name_latin", sa.String(length=180), server_default="", nullable=False))
    # Run data backfills after the batch table has been recreated with its new column.
    # Use the stable legacy `name` field so this remains safe regardless of which
    # independent locale branch Alembic applies first.
    op.execute("UPDATE products SET name_latin = CASE WHEN name <> '' THEN name ELSE '' END")
    with op.batch_alter_table("categories") as batch_op:
        batch_op.add_column(sa.Column("name_latin", sa.String(length=120), server_default="", nullable=False))
    op.execute("UPDATE categories SET name_latin = CASE WHEN name <> '' THEN name ELSE '' END")
    with op.batch_alter_table("bundles") as batch_op:
        batch_op.add_column(sa.Column("image_path", sa.String(length=260), server_default="", nullable=False))
    op.create_table(
        "campaign_products",
        sa.Column("campaign_id", sa.Integer(), sa.ForeignKey("campaigns.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_index("ix_campaign_products_product_id", "campaign_products", ["product_id"])


def downgrade() -> None:
    op.drop_index("ix_campaign_products_product_id", table_name="campaign_products")
    op.drop_table("campaign_products")
    with op.batch_alter_table("bundles") as batch_op:
        batch_op.drop_column("image_path")
    with op.batch_alter_table("categories") as batch_op:
        batch_op.drop_column("name_latin")
    with op.batch_alter_table("products") as batch_op:
        batch_op.drop_column("name_latin")
