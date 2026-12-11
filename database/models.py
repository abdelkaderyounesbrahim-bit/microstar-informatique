from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy import (
    Boolean, CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, JSON,
    Numeric, String, Table, Text, UniqueConstraint, false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


def utcnow_naive() -> datetime:
    """Persist UTC timestamps as naive UTC for consistent SQLite/PostgreSQL behavior."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


offer_products = Table(
    "offer_products", Base.metadata,
    Column("offer_id", ForeignKey("offers.id", ondelete="CASCADE"), primary_key=True),
    Column("product_id", ForeignKey("products.id", ondelete="CASCADE"), primary_key=True),
)


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("slug", name="uq_category_slug"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    name_ar: Mapped[str] = mapped_column(String(120), default="", server_default="", nullable=False)
    name_fr: Mapped[str] = mapped_column(String(120), default="", server_default="", nullable=False)
    name_en: Mapped[str] = mapped_column(String(120), default="", server_default="", nullable=False)
    name_latin: Mapped[str] = mapped_column(String(120), default="", server_default="", nullable=False)
    slug: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    image_path: Mapped[str] = mapped_column(String(260), default="", server_default="", nullable=False)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)

    parent: Mapped[Category | None] = relationship(remote_side="Category.id", back_populates="children")
    children: Mapped[list[Category]] = relationship(back_populates="parent")
    products: Mapped[list[Product]] = relationship(back_populates="category")

    def __repr__(self):
        return f"Category({self.name!r})"


class Brand(Base):
    __tablename__ = "brands"
    __table_args__ = (UniqueConstraint("name", name="uq_brand_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)

    def __repr__(self):
        return f"Brand({self.name!r})"


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_product_price_nonnegative"),
        CheckConstraint("compare_at_price IS NULL OR compare_at_price >= price", name="ck_product_compare_price"),
        Index("ix_product_active_category", "is_active", "category_id"),
        Index("ix_product_brand_active", "brand", "is_active"),
        Index("ix_product_price_active", "price", "is_active"),
        Index("ix_product_created_active", "created_at", "is_active"),
        Index("ix_products_view_count", "view_count"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    name_ar: Mapped[str] = mapped_column(String(180), default="", server_default="", nullable=False)
    name_fr: Mapped[str] = mapped_column(String(180), default="", server_default="", nullable=False)
    name_en: Mapped[str] = mapped_column(String(180), default="", server_default="", nullable=False)
    name_latin: Mapped[str] = mapped_column(String(180), default="", server_default="", nullable=False)
    slug: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    sku: Mapped[str | None] = mapped_column(String(80), unique=True, nullable=True)
    brand: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    short_description: Mapped[str] = mapped_column(String(260), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    compare_at_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    image_path: Mapped[str] = mapped_column(String(260), default="", nullable=False)
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive, nullable=False)
    view_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    seo_title: Mapped[str] = mapped_column(String(180), default="", server_default="", nullable=False)
    seo_description: Mapped[str] = mapped_column(String(320), default="", server_default="", nullable=False)

    category: Mapped[Category | None] = relationship(back_populates="products")
    offers: Mapped[list[Offer]] = relationship(secondary=offer_products, back_populates="products")
    order_items: Mapped[list[OrderItem]] = relationship(back_populates="product")

    @property
    def is_discounted(self) -> bool:
        return self.compare_at_price is not None and self.compare_at_price > self.price

    @property
    def discount_percent(self) -> int:
        if not self.is_discounted or not self.compare_at_price:
            return 0
        percentage = (
            (self.compare_at_price - self.price)
            / self.compare_at_price
            * 100
        )
        return int(percentage.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


class Offer(Base):
    __tablename__ = "offers"
    __table_args__ = (
        CheckConstraint("discount_value > 0", name="ck_offer_discount_positive"),
        CheckConstraint("discount_type IN ('percent', 'fixed')", name="ck_offer_discount_type"),
        Index("ix_offer_active_dates", "is_active", "starts_at", "ends_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    discount_type: Mapped[str] = mapped_column(String(12), default="percent", nullable=False)
    discount_value: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True)
    is_flash_deal: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)

    products: Mapped[list[Product]] = relationship(secondary=offer_products, back_populates="offers")
    category: Mapped[Category | None] = relationship()

    @property
    def is_current(self) -> bool:
        now = utcnow_naive()
        has_started = self.starts_at is None or self.starts_at <= now
        has_not_expired = self.ends_at is None or self.ends_at >= now
        return self.is_active and has_started and has_not_expired

    def apply(self, price: Decimal) -> Decimal:
        if self.discount_type == "percent":
            value = price * (Decimal("100") - self.discount_value) / Decimal("100")
        else:
            value = price - self.discount_value
        return max(Decimal("0"), value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


bundle_products = Table(
    "bundle_products", Base.metadata,
    Column("bundle_id", ForeignKey("bundles.id", ondelete="CASCADE"), primary_key=True),
    Column("product_id", ForeignKey("products.id", ondelete="CASCADE"), primary_key=True),
)

campaign_products = Table(
    "campaign_products", Base.metadata,
    Column("campaign_id", ForeignKey("campaigns.id", ondelete="CASCADE"), primary_key=True),
    Column("product_id", ForeignKey("products.id", ondelete="CASCADE"), primary_key=True),
    Index("ix_campaign_products_product_id", "product_id"),
)


class Campaign(Base):
    __tablename__ = "campaigns"
    __table_args__ = (
        Index("ix_campaign_active_dates", "is_active", "starts_at", "ends_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    banner_path: Mapped[str] = mapped_column(String(260), default="", nullable=False)
    campaign_type: Mapped[str] = mapped_column(String(32), default="custom", server_default="custom", nullable=False)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)
    products: Mapped[list[Product]] = relationship(secondary=campaign_products)


class Bundle(Base):
    __tablename__ = "bundles"
    __table_args__ = (
        CheckConstraint("bundle_price >= 0", name="ck_bundle_price_nonnegative"),
        Index("ix_bundle_active_created", "is_active", "created_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    bundle_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    image_path: Mapped[str] = mapped_column(String(260), default="", server_default="", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)
    products: Mapped[list[Product]] = relationship(secondary="bundle_products")


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("status IN ('new', 'contacted', 'confirmed', 'cancelled')", name="ck_order_status"),
        CheckConstraint("subtotal >= 0", name="ck_order_subtotal_nonnegative"),
        CheckConstraint("total >= 0", name="ck_order_total_nonnegative"),
        Index("ix_order_status_created", "status", "created_at"),
        Index("ix_order_phone_created", "phone", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    checkout_nonce_hash: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    first_name: Mapped[str] = mapped_column(String(80), nullable=False)
    last_name: Mapped[str] = mapped_column(String(80), nullable=False)
    phone: Mapped[str] = mapped_column(String(24), nullable=False)
    wilaya: Mapped[str] = mapped_column(String(100), nullable=False)
    municipality: Mapped[str] = mapped_column(String(100), nullable=False)
    address: Mapped[str] = mapped_column(String(260), default="", nullable=False)
    customer_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    internal_note: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="new", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)

    items: Mapped[list[OrderItem]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="OrderItem.id",
    )


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_item_quantity_positive"),
        CheckConstraint("unit_price >= 0", name="ck_order_item_price_nonnegative"),
        CheckConstraint("line_total >= 0", name="ck_order_item_total_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    product_name: Mapped[str] = mapped_column(String(180), nullable=False)
    bundle_id: Mapped[int | None] = mapped_column(ForeignKey("bundles.id", ondelete="SET NULL"), nullable=True, index=True)
    bundle_snapshot: Mapped[str] = mapped_column(Text, default="[]", server_default="[]", nullable=False)
    sku: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    order: Mapped[Order] = relationship(back_populates="items")
    product: Mapped[Product | None] = relationship(back_populates="order_items")


class AdminUser(Base):
    __tablename__ = "admin_users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(300), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    session_version: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    totp_secret_encrypted: Mapped[str | None] = mapped_column(String(512), nullable=True)
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    totp_last_counter: Mapped[int | None] = mapped_column(Integer, nullable=True)
    totp_pending_secret_encrypted: Mapped[str | None] = mapped_column(String(512), nullable=True)
    totp_pending_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    totp_pending_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AdminSecuritySettings(Base):
    """Persistent MFA policy for the store's single administrator account."""

    __tablename__ = "admin_security_settings"

    # Singleton row: id is deliberately fixed to 1 by the API.
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    updated_by_admin_id: Mapped[int | None] = mapped_column(
        ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow_naive, onupdate=utcnow_naive, nullable=False
    )


class AdminRecoveryCode(Base):
    """One-time hashed recovery codes for the single administrator account."""

    __tablename__ = "admin_recovery_codes"
    __table_args__ = (
        UniqueConstraint("code_hash", name="uq_admin_recovery_code_hash"),
        Index("ix_admin_recovery_admin_used", "admin_user_id", "used_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    admin_user_id: Mapped[int] = mapped_column(
        ForeignKey("admin_users.id", ondelete="CASCADE"), nullable=False
    )
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AdminAuditLog(Base):
    """Minimal security audit trail; never stores credentials or request bodies."""

    __tablename__ = "admin_audit_logs"
    __table_args__ = (
        Index("ix_admin_audit_created", "created_at"),
        Index("ix_admin_audit_actor_created", "admin_user_id", "created_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    admin_user_id: Mapped[int | None] = mapped_column(ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True)
    event: Mapped[str] = mapped_column(String(40), nullable=False)
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    path: Mapped[str] = mapped_column(String(240), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    request_id: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    client_ip_hash: Mapped[str] = mapped_column(String(64), default="", server_default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)


class BlogPost(Base):
    __tablename__ = "blog_posts"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_blog_posts_slug"),
        Index("ix_blog_published_date", "is_published", "published_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    slug: Mapped[str] = mapped_column(String(240), nullable=False)
    excerpt: Mapped[str] = mapped_column(String(500), default="", server_default="", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    cover_image: Mapped[str] = mapped_column(String(260), default="", server_default="", nullable=False)
    meta_title: Mapped[str] = mapped_column(String(180), default="", server_default="", nullable=False)
    meta_description: Mapped[str] = mapped_column(String(320), default="", server_default="", nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive, nullable=False)


class HomePageSettings(Base):
    """Curated storefront sections controlled by the administrator."""

    __tablename__ = "home_page_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    featured_product_ids: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)
    featured_mode: Mapped[str] = mapped_column(String(12), default="auto", server_default="auto", nullable=False)
    recommended_mode: Mapped[str] = mapped_column(String(12), default="auto", server_default="auto", nullable=False)
    recommended_product_ids: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive, nullable=False)
