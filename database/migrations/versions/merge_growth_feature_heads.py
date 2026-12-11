"""Merge localized-name and campaign-product migration branches.

The two preceding branches alter separate fields on products/categories and
separate growth-feature tables. This merge revision makes `upgrade head`
well-defined for fresh installs and existing databases.
"""

revision = "f9a2d0c8e741"
down_revision = ("b7c4a2d91e60", "c83f6a219d40")
branch_labels = None
depends_on = None


def upgrade() -> None:
    # All schema operations are performed by the two parent revisions.
    pass


def downgrade() -> None:
    # Merge-only revision: the parent branches retain their own downgrades.
    pass
