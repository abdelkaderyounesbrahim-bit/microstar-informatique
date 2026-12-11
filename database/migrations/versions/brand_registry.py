"""Add a managed brand registry and import existing product brands.

Revision ID: c34a6f2b9d10
Revises: 85a001f163c3
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa

revision = "c34a6f2b9d10"
down_revision = "85a001f163c3"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "brands",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("name", name="uq_brand_name"),
    )
    op.create_index("ix_brands_name", "brands", ["name"], unique=False)

    bind = op.get_bind()
    existing_names = bind.execute(sa.text(
        "SELECT DISTINCT TRIM(brand) FROM products "
        "WHERE brand IS NOT NULL AND TRIM(brand) <> '' ORDER BY TRIM(brand)"
    )).all()
    for row in existing_names:
        bind.execute(
            sa.text("INSERT INTO brands (name, is_active, created_at) VALUES (:name, :active, CURRENT_TIMESTAMP)"),
            {"name": row[0][:100], "active": True},
        )


def downgrade():
    op.drop_index("ix_brands_name", table_name="brands")
    op.drop_table("brands")
