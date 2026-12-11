"""Normalize known legacy campaign and bundle titles to Arabic editorial content."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# A readable revision ID is used for this new migration. Existing revision IDs
# are intentionally preserved because deployed databases already record them.
revision = "campaign_bundle_arabic_v2"
down_revision = "c6b91e2a4f73"
branch_labels = None
depends_on = None

CAMPAIGN_CONTENT = {
    "collection travail & études": (
        "مجموعة العمل والدراسة",
        "تجهيزات موثوقة للدراسة والأعمال المكتبية والعمل عن بُعد.",
    ),
    "work & study collection": (
        "مجموعة العمل والدراسة",
        "تجهيزات موثوقة للدراسة والأعمال المكتبية والعمل عن بُعد.",
    ),
    "work and study collection": (
        "مجموعة العمل والدراسة",
        "تجهيزات موثوقة للدراسة والأعمال المكتبية والعمل عن بُعد.",
    ),
    "univers gaming": (
        "عالم الألعاب",
        "تشكيلة مختارة من حواسيب الألعاب والملحقات ومكونات الحاسوب لأداء وتجربة أفضل.",
    ),
    "gaming universe": (
        "عالم الألعاب",
        "تشكيلة مختارة من حواسيب الألعاب والملحقات ومكونات الحاسوب لأداء وتجربة أفضل.",
    ),
    "gaming world": (
        "عالم الألعاب",
        "تشكيلة مختارة من حواسيب الألعاب والملحقات ومكونات الحاسوب لأداء وتجربة أفضل.",
    ),
    "offres de fin d'année": (
        "عروض نهاية السنة",
        "استفد من عروض مختارة على أجهزة الإعلام الآلي والملحقات بمناسبة نهاية السنة.",
    ),
    "year-end offers": (
        "عروض نهاية السنة",
        "استفد من عروض مختارة على أجهزة الإعلام الآلي والملحقات بمناسبة نهاية السنة.",
    ),
    "year end offers": (
        "عروض نهاية السنة",
        "استفد من عروض مختارة على أجهزة الإعلام الآلي والملحقات بمناسبة نهاية السنة.",
    ),
    "end of year offers": (
        "عروض نهاية السنة",
        "استفد من عروض مختارة على أجهزة الإعلام الآلي والملحقات بمناسبة نهاية السنة.",
    ),
}

BUNDLE_CONTENT = {
    "pack étudiant": (
        "باقة الطالب",
        "حاسوب محمول مع لوحة مفاتيح وفأرة لتجهيز مساحة دراسة عملية ومتكاملة.",
    ),
    "student pack": (
        "باقة الطالب",
        "حاسوب محمول مع لوحة مفاتيح وفأرة لتجهيز مساحة دراسة عملية ومتكاملة.",
    ),
    "pack bureau essentiel": (
        "باقة المكتب الأساسية",
        "حاسوب مكتبي مع شاشة لتجهيز مساحة عمل مريحة وفعالة.",
    ),
    "essential office pack": (
        "باقة المكتب الأساسية",
        "حاسوب مكتبي مع شاشة لتجهيز مساحة عمل مريحة وفعالة.",
    ),
    "pack impression": (
        "باقة الطباعة",
        "طابعة مع ملحقات أساسية لتلبية احتياجات الطباعة اليومية.",
    ),
    "printing pack": (
        "باقة الطباعة",
        "طابعة مع ملحقات أساسية لتلبية احتياجات الطباعة اليومية.",
    ),
    "pack upgrade ryzen": (
        "باقة ترقية Ryzen",
        "معالج Ryzen ولوحة أم B550 وذاكرة DDR4 لترقية متوازنة للحاسوب المكتبي.",
    ),
    "ryzen upgrade pack": (
        "باقة ترقية Ryzen",
        "معالج Ryzen ولوحة أم B550 وذاكرة DDR4 لترقية متوازنة للحاسوب المكتبي.",
    ),
    "pack présentation": (
        "باقة العروض التقديمية",
        "جهاز عرض Epson مع كابل HDMI للاجتماعات والتكوين والعروض التقديمية.",
    ),
    "presentation pack": (
        "باقة العروض التقديمية",
        "جهاز عرض Epson مع كابل HDMI للاجتماعات والتكوين والعروض التقديمية.",
    ),
    "pack bureau confort": (
        "باقة المكتب المريح",
        "مكتب بعرض 120 سم وكرسي مريح بظهر شبكي لتجهيز مساحة العمل.",
    ),
    "comfort office pack": (
        "باقة المكتب المريح",
        "مكتب بعرض 120 سم وكرسي مريح بظهر شبكي لتجهيز مساحة العمل.",
    ),
    "pack bureau ikea": (
        "باقة مكتب IKEA",
        "مكتب IKEA LAGKAPTEN / ADILS مع كرسي IKEA MARKUS المريح.",
    ),
    "ikea office pack": (
        "باقة مكتب IKEA",
        "مكتب IKEA LAGKAPTEN / ADILS مع كرسي IKEA MARKUS المريح.",
    ),
}


def _normalise_title(value: str) -> str:
    return " ".join(value.casefold().replace("’", "'").split())


def _normalise_legacy_rows(table_name: str, mapping: dict[str, tuple[str, str]]) -> None:
    table = sa.table(
        table_name,
        sa.column("id", sa.Integer()),
        sa.column("title", sa.String(180)),
        sa.column("description", sa.Text()),
    )
    connection = op.get_bind()
    rows = connection.execute(sa.select(table.c.id, table.c.title)).mappings()
    for row in rows:
        replacement = mapping.get(_normalise_title(row["title"] or ""))
        if replacement:
            connection.execute(
                sa.update(table)
                .where(table.c.id == row["id"])
                .values(title=replacement[0], description=replacement[1])
            )


def upgrade() -> None:
    _normalise_legacy_rows("campaigns", CAMPAIGN_CONTENT)
    _normalise_legacy_rows("bundles", BUNDLE_CONTENT)


def downgrade() -> None:
    # Do not translate merchant editorial content back to English/French.
    # The migration only normalizes a known set of legacy display names.
    pass
