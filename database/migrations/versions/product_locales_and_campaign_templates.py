"""Add localized product names and campaign presets."""
from alembic import op
import sqlalchemy as sa

revision = "c83f6a219d40"
down_revision = "ab31c7e9d420"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("products") as batch_op:
        batch_op.add_column(sa.Column("name_ar", sa.String(length=180), server_default="", nullable=False))
        batch_op.add_column(sa.Column("name_fr", sa.String(length=180), server_default="", nullable=False))
        batch_op.add_column(sa.Column("name_en", sa.String(length=180), server_default="", nullable=False))
    with op.batch_alter_table("campaigns") as batch_op:
        batch_op.add_column(sa.Column("campaign_type", sa.String(length=32), server_default="custom", nullable=False))


def downgrade() -> None:
    with op.batch_alter_table("campaigns") as batch_op:
        batch_op.drop_column("campaign_type")
    with op.batch_alter_table("products") as batch_op:
        batch_op.drop_column("name_en")
        batch_op.drop_column("name_fr")
        batch_op.drop_column("name_ar")
