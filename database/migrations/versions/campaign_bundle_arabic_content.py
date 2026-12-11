"""Localize built-in campaign and bundle sample content to Arabic."""

from alembic import op
import sqlalchemy as sa

revision = "c6b91e2a4f73"
down_revision = "0a7c6d1e9f32"
branch_labels = None
depends_on = None

CAMPAIGNS = {
    "Collection Travail & Études": (
        "مجموعة العمل والدراسة",
        "تجهيزات موثوقة للدراسة والأعمال المكتبية والعمل عن بُعد.",
    ),
    "Univers Gaming": (
        "عالم الألعاب",
        "تشكيلة مختارة من حواسيب الألعاب والملحقات ومكونات الحاسوب لأداء وتجربة أفضل.",
    ),
    "Offres de fin d'année": (
        "عروض نهاية السنة",
        "استفد من عروض مختارة على أجهزة الإعلام الآلي والملحقات بمناسبة نهاية السنة.",
    ),
}

BUNDLES = {
    "Pack Étudiant": (
        "باقة الطالب",
        "حاسوب محمول مع لوحة مفاتيح وفأرة لتجهيز مساحة دراسة عملية ومتكاملة.",
    ),
    "Pack Bureau Essentiel": (
        "باقة المكتب الأساسية",
        "حاسوب مكتبي مع شاشة لتجهيز مساحة عمل مريحة وفعالة.",
    ),
    "Pack Impression": (
        "باقة الطباعة",
        "طابعة مع ملحقات أساسية لتلبية احتياجات الطباعة اليومية.",
    ),
    "Pack Upgrade Ryzen": (
        "باقة ترقية Ryzen",
        "معالج Ryzen ولوحة أم B550 وذاكرة DDR4 لترقية متوازنة للحاسوب المكتبي.",
    ),
    "Pack Présentation": (
        "باقة العروض التقديمية",
        "جهاز عرض Epson مع كابل HDMI للاجتماعات والتكوين والعروض التقديمية.",
    ),
    "Pack Bureau Confort": (
        "باقة المكتب المريح",
        "مكتب بعرض 120 سم وكرسي مريح بظهر شبكي لتجهيز مساحة العمل.",
    ),
    "Pack Bureau IKEA": (
        "باقة مكتب IKEA",
        "مكتب IKEA LAGKAPTEN / ADILS مع كرسي IKEA MARKUS المريح.",
    ),
}


def _replace_content(table_name: str, mapping: dict[str, tuple[str, str]]) -> None:
    table = sa.table(
        table_name,
        sa.column("title", sa.String()),
        sa.column("description", sa.Text()),
    )
    connection = op.get_bind()
    for old_title, (new_title, new_description) in mapping.items():
        connection.execute(
            sa.update(table)
            .where(table.c.title == old_title)
            .values(title=new_title, description=new_description)
        )


def upgrade() -> None:
    _replace_content("campaigns", CAMPAIGNS)
    _replace_content("bundles", BUNDLES)


def downgrade() -> None:
    campaign_rollback = {
        "مجموعة العمل والدراسة": (
            "Collection Travail & Études",
            "Des configurations fiables pour les études, la bureautique et le télétravail.",
        ),
        "عالم الألعاب": (
            "Univers Gaming",
            "Découvrez une sélection gaming : PC portables, périphériques et composants.",
        ),
        "عروض نهاية السنة": (
            "Offres de fin d'année",
            "Des offres sélectionnées sur les produits informatiques et accessoires.",
        ),
    }
    bundle_rollback = {
        "باقة الطالب": (
            "Pack Étudiant",
            "Ordinateur portable et ensemble clavier/souris pour un espace d'étude complet.",
        ),
        "باقة المكتب الأساسية": (
            "Pack Bureau Essentiel",
            "PC de bureau accompagné d'un écran pour démarrer votre espace professionnel.",
        ),
        "باقة الطباعة": (
            "Pack Impression",
            "Imprimante et accessoires pour vos documents au quotidien.",
        ),
        "باقة ترقية Ryzen": (
            "Pack Upgrade Ryzen",
            "Processeur Ryzen, carte mère B550 et mémoire DDR4 pour une mise à niveau desktop équilibrée.",
        ),
        "باقة العروض التقديمية": (
            "Pack Présentation",
            "Vidéoprojecteur Epson et câble HDMI pour les réunions, formations et présentations.",
        ),
        "باقة المكتب المريح": (
            "Pack Bureau Confort",
            "Bureau de 120 cm et fauteuil ergonomique en maille pour votre espace de travail.",
        ),
        "باقة مكتب IKEA": (
            "Pack Bureau IKEA",
            "Bureau IKEA LAGKAPTEN / ADILS et fauteuil ergonomique IKEA MARKUS.",
        ),
    }
    _replace_content("campaigns", campaign_rollback)
    _replace_content("bundles", bundle_rollback)
