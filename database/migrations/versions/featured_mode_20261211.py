"""Add automatic/manual selection mode for featured homepage products."""
from alembic import op
import sqlalchemy as sa

revision = "featured_mode_20261211"
down_revision = "admin_audit_append_only_20261211"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "home_page_settings",
        sa.Column("featured_mode", sa.String(length=12), nullable=False, server_default="auto"),
    )
    # Preserve existing hand-picked lists when upgrading older installations.
    connection = op.get_bind()
    rows = connection.execute(
        sa.text("SELECT id, featured_product_ids FROM home_page_settings")
    ).mappings().all()
    for row in rows:
        value = row["featured_product_ids"]
        if isinstance(value, str):
            import json
            try:
                value = json.loads(value)
            except (TypeError, ValueError):
                value = []
        mode = "manual" if isinstance(value, list) and len(value) > 0 else "auto"
        connection.execute(
            sa.text("UPDATE home_page_settings SET featured_mode = :mode WHERE id = :id"),
            {"mode": mode, "id": row["id"]},
        )


def downgrade() -> None:
    op.drop_column("home_page_settings", "featured_mode")
