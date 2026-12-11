"""Add query indexes used by public promotions and administration filters."""

from alembic import op

revision = "e65d82a1c901"
down_revision = "da92c4b8f611"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_campaign_active_dates",
        "campaigns",
        ["is_active", "starts_at", "ends_at"],
    )
    op.create_index(
        "ix_bundle_active_created",
        "bundles",
        ["is_active", "created_at"],
    )
    op.create_index(
        "ix_offer_active_dates",
        "offers",
        ["is_active", "starts_at", "ends_at"],
    )

    # These guards are also declared on SQLAlchemy models. Add them through
    # batch mode so both SQLite (development/tests) and PostgreSQL are supported.
    with op.batch_alter_table("orders") as batch_op:
        batch_op.create_check_constraint(
            "ck_order_subtotal_nonnegative", "subtotal >= 0"
        )

    with op.batch_alter_table("order_items") as batch_op:
        batch_op.create_check_constraint(
            "ck_order_item_total_nonnegative", "line_total >= 0"
        )


def downgrade() -> None:
    with op.batch_alter_table("order_items") as batch_op:
        batch_op.drop_constraint("ck_order_item_total_nonnegative", type_="check")

    with op.batch_alter_table("orders") as batch_op:
        batch_op.drop_constraint("ck_order_subtotal_nonnegative", type_="check")

    op.drop_index("ix_offer_active_dates", table_name="offers")
    op.drop_index("ix_bundle_active_created", table_name="bundles")
    op.drop_index("ix_campaign_active_dates", table_name="campaigns")
