"""Make administrator MFA opt-in and add one-time recovery codes."""
from alembic import op
import sqlalchemy as sa

revision = "optional_mfa_recovery_20261211"
down_revision = "mfa_enroll_20261211"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "admin_recovery_codes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "admin_user_id",
            sa.Integer(),
            sa.ForeignKey("admin_users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("used_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("code_hash", name="uq_admin_recovery_code_hash"),
    )
    op.create_index(
        "ix_admin_recovery_admin_used",
        "admin_recovery_codes",
        ["admin_user_id", "used_at"],
    )

    bind = op.get_bind()
    # MFA is a dashboard choice, not a mandatory first-login wizard. Existing
    # authenticator enrollment is retained, but the next enable action will
    # rotate the authenticator seed and issue a fresh one-time recovery set.
    bind.execute(sa.text("UPDATE admin_security_settings SET mfa_enabled = FALSE, updated_at = CURRENT_TIMESTAMP WHERE id = 1"))
    bind.execute(sa.text("UPDATE admin_users SET session_version = session_version + 1 WHERE is_active = TRUE"))


def downgrade() -> None:
    op.drop_index("ix_admin_recovery_admin_used", table_name="admin_recovery_codes")
    op.drop_table("admin_recovery_codes")
