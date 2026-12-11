"""Add short-lived, browser-bound TOTP enrollment state for the single admin."""
from alembic import op
import sqlalchemy as sa

revision = "mfa_enroll_20261211"
down_revision = "admin_mfa_settings_20261211"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("admin_users", sa.Column("totp_pending_secret_encrypted", sa.String(length=512), nullable=True))
    op.add_column("admin_users", sa.Column("totp_pending_token_hash", sa.String(length=64), nullable=True))
    op.add_column("admin_users", sa.Column("totp_pending_expires_at", sa.DateTime(), nullable=True))
    # Secure-by-default rollout: the first password login enters the browser
    # enrollment wizard when the single admin has not enrolled an authenticator.
    bind = op.get_bind()
    bind.execute(sa.text("UPDATE admin_security_settings SET mfa_enabled = TRUE WHERE id = 1"))
    bind.execute(sa.text("UPDATE admin_users SET session_version = session_version + 1 WHERE is_active = TRUE"))
    bind.execute(sa.text("""
        INSERT INTO admin_security_settings (id, mfa_enabled, updated_at)
        SELECT 1, TRUE, CURRENT_TIMESTAMP
        WHERE NOT EXISTS (SELECT 1 FROM admin_security_settings WHERE id = 1)
    """))


def downgrade() -> None:
    op.drop_column("admin_users", "totp_pending_expires_at")
    op.drop_column("admin_users", "totp_pending_token_hash")
    op.drop_column("admin_users", "totp_pending_secret_encrypted")
