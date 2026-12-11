"""Add store growth features: SEO, views, category deals, bundles in orders and blog."""
from alembic import op
import sqlalchemy as sa

revision = "ab31c7e9d420"
down_revision = "f1a3c9d2b7e4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("categories") as batch_op:
        batch_op.add_column(sa.Column("name_en", sa.String(length=120), server_default="", nullable=False))
    with op.batch_alter_table("products") as batch_op:
        batch_op.add_column(sa.Column("view_count", sa.Integer(), server_default="0", nullable=False))
        batch_op.add_column(sa.Column("seo_title", sa.String(length=180), server_default="", nullable=False))
        batch_op.add_column(sa.Column("seo_description", sa.String(length=320), server_default="", nullable=False))
        batch_op.create_index("ix_products_view_count", ["view_count"])
    with op.batch_alter_table("offers") as batch_op:
        batch_op.add_column(sa.Column("category_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("is_flash_deal", sa.Boolean(), server_default=sa.false(), nullable=False))
        batch_op.create_foreign_key("fk_offers_category_id_categories", "categories", ["category_id"], ["id"], ondelete="SET NULL")
        batch_op.create_index("ix_offers_category_id", ["category_id"])
    with op.batch_alter_table("orders") as batch_op:
        batch_op.add_column(sa.Column("internal_note", sa.Text(), server_default="", nullable=False))
    with op.batch_alter_table("order_items") as batch_op:
        batch_op.add_column(sa.Column("bundle_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("bundle_snapshot", sa.Text(), server_default="[]", nullable=False))
        batch_op.create_foreign_key("fk_order_items_bundle_id_bundles", "bundles", ["bundle_id"], ["id"], ondelete="SET NULL")
        batch_op.create_index("ix_order_items_bundle_id", ["bundle_id"])
    op.create_table(
        "blog_posts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("slug", sa.String(length=240), nullable=False),
        sa.Column("excerpt", sa.String(length=500), server_default="", nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("cover_image", sa.String(length=260), server_default="", nullable=False),
        sa.Column("meta_title", sa.String(length=180), server_default="", nullable=False),
        sa.Column("meta_description", sa.String(length=320), server_default="", nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("slug", name="uq_blog_posts_slug"),
    )
    op.create_index("ix_blog_posts_slug", "blog_posts", ["slug"])
    op.create_index("ix_blog_published_date", "blog_posts", ["is_published", "published_at"])


def downgrade() -> None:
    with op.batch_alter_table("categories") as batch_op:
        batch_op.drop_column("name_en")
    op.drop_index("ix_blog_published_date", table_name="blog_posts")
    op.drop_index("ix_blog_posts_slug", table_name="blog_posts")
    op.drop_table("blog_posts")
    with op.batch_alter_table("order_items") as batch_op:
        batch_op.drop_index("ix_order_items_bundle_id")
        batch_op.drop_constraint("fk_order_items_bundle_id_bundles", type_="foreignkey")
        batch_op.drop_column("bundle_snapshot")
        batch_op.drop_column("bundle_id")
    with op.batch_alter_table("orders") as batch_op:
        batch_op.drop_column("internal_note")
    with op.batch_alter_table("offers") as batch_op:
        batch_op.drop_index("ix_offers_category_id")
        batch_op.drop_constraint("fk_offers_category_id_categories", type_="foreignkey")
        batch_op.drop_column("is_flash_deal")
        batch_op.drop_column("category_id")
    with op.batch_alter_table("categories") as batch_op:
        batch_op.add_column(sa.Column("name_en", sa.String(length=120), server_default="", nullable=False))
    with op.batch_alter_table("products") as batch_op:
        batch_op.drop_index("ix_products_view_count")
        batch_op.drop_column("seo_description")
        batch_op.drop_column("seo_title")
        batch_op.drop_column("view_count")
