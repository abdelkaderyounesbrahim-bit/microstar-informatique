"""Add optional category image path."""

from alembic import op
import sqlalchemy as sa

revision = "f1a3c9d2b7e4"
down_revision = "e65d82a1c901"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("categories") as batch_op:
        batch_op.add_column(
            sa.Column("image_path", sa.String(length=260), nullable=False, server_default="")
        )


def downgrade() -> None:
    with op.batch_alter_table("categories") as batch_op:
        batch_op.drop_column("image_path")
