"""Add editable storefront featured and recommended product selections."""
from alembic import op
import sqlalchemy as sa

revision = "0a7c6d1e9f32"
down_revision = "f9a2d0c8e741"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table(
        "home_page_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("featured_product_ids", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("recommended_mode", sa.String(length=12), nullable=False, server_default="auto"),
        sa.Column("recommended_product_ids", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.current_timestamp()),
    )

def downgrade() -> None:
    op.drop_table("home_page_settings")
