"""Drop non-unique indexes already covered by unique or composite indexes."""
from alembic import op
import sqlalchemy as sa

revision = "remove_redundant_idx_20261211"
down_revision = "order_ref_capacity_20261211"
branch_labels = None
depends_on = None

_REDUNDANT_INDEXES = (
    ("blog_posts", "ix_blog_posts_slug"),
    ("brands", "ix_brands_name"),
    ("categories", "ix_categories_slug"),
    ("products", "ix_products_brand"),
)


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    for table_name, index_name in _REDUNDANT_INDEXES:
        existing = {item["name"] for item in inspector.get_indexes(table_name)}
        if index_name in existing:
            op.drop_index(index_name, table_name=table_name)


def downgrade() -> None:
    for table_name, index_name in _REDUNDANT_INDEXES:
        op.create_index(index_name, table_name, ["slug" if table_name in {"blog_posts", "categories"} else "name" if table_name == "brands" else "brand"], unique=False)
