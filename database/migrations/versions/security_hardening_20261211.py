"""Add administrator MFA, revocable sessions, audit events and checkout idempotency."""
from alembic import op
import sqlalchemy as sa

revision = "security_hardening_20261211"
down_revision = "campaign_bundle_arabic_v2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("admin_users", sa.Column("session_version", sa.Integer(), server_default="1", nullable=False))
    op.add_column("admin_users", sa.Column("totp_secret_encrypted", sa.String(length=512), nullable=True))
    op.add_column("admin_users", sa.Column("totp_enabled", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("admin_users", sa.Column("totp_last_counter", sa.Integer(), nullable=True))
    op.add_column("orders", sa.Column("checkout_nonce_hash", sa.String(length=64), nullable=True))
    op.create_index("ix_orders_checkout_nonce_hash", "orders", ["checkout_nonce_hash"], unique=True)

    op.create_table(
        "admin_audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("admin_user_id", sa.Integer(), sa.ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event", sa.String(length=40), nullable=False),
        sa.Column("method", sa.String(length=10), nullable=False),
        sa.Column("path", sa.String(length=240), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("request_id", sa.String(length=40), nullable=False),
        sa.Column("client_ip_hash", sa.String(length=64), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_admin_audit_created", "admin_audit_logs", ["created_at"])
    op.create_index("ix_admin_audit_actor_created", "admin_audit_logs", ["admin_user_id", "created_at"])
    op.create_index("ix_admin_audit_logs_request_id", "admin_audit_logs", ["request_id"])


def downgrade() -> None:
    op.drop_index("ix_admin_audit_logs_request_id", table_name="admin_audit_logs")
    op.drop_index("ix_admin_audit_actor_created", table_name="admin_audit_logs")
    op.drop_index("ix_admin_audit_created", table_name="admin_audit_logs")
    op.drop_table("admin_audit_logs")
    op.drop_index("ix_orders_checkout_nonce_hash", table_name="orders")
    op.drop_column("orders", "checkout_nonce_hash")
    op.drop_column("admin_users", "totp_last_counter")
    op.drop_column("admin_users", "totp_enabled")
    op.drop_column("admin_users", "totp_secret_encrypted")
    op.drop_column("admin_users", "session_version")
