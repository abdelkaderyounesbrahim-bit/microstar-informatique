"""Persist the administrator MFA policy for dashboard management."""
from alembic import op
import sqlalchemy as sa

revision = "admin_mfa_settings_20261211"
down_revision = "featured_mode_20261211"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "admin_security_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("mfa_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "updated_by_admin_id",
            sa.Integer(),
            sa.ForeignKey("admin_users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )


def downgrade() -> None:
    op.drop_table("admin_security_settings")
