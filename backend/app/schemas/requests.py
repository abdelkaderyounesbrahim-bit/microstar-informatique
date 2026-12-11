from __future__ import annotations

from pydantic import BaseModel, Field, StrictBool, StrictInt, field_validator, model_validator


class LoginInput(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=1, max_length=256)
    totp_code: str | None = Field(default=None, pattern=r"^\d{6}$")
    recovery_code: str | None = Field(default=None, min_length=32, max_length=39, pattern=r"^[A-Fa-f0-9-]+$")

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value: object) -> str:
        return str(value or "").strip().lower()

    @model_validator(mode="after")
    def allow_one_mfa_proof(self):
        if self.totp_code and self.recovery_code:
            raise ValueError("provide_only_one_mfa_proof")
        return self


class AdminMfaSettingsInput(BaseModel):
    enabled: StrictBool
    current_password: str = Field(min_length=1, max_length=256)
    totp_code: str | None = Field(default=None, pattern=r"^\d{6}$")
    recovery_code: str | None = Field(default=None, min_length=32, max_length=39, pattern=r"^[A-Fa-f0-9-]+$")

    @model_validator(mode="after")
    def allow_one_mfa_proof(self):
        if self.totp_code and self.recovery_code:
            raise ValueError("provide_only_one_mfa_proof")
        return self


class AdminMfaEnrollmentStartInput(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)


class AdminMfaEnrollmentConfirmInput(BaseModel):
    totp_code: str = Field(pattern=r"^\d{6}$")

class CartItemInput(BaseModel):
    product_id: int = Field(gt=0, strict=True)
    quantity: int = Field(default=1, ge=1, le=99, strict=True)


class QuantityInput(BaseModel):
    quantity: int = Field(ge=1, le=99, strict=True)


class BundleCartInput(BaseModel):
    bundle_id: int = Field(gt=0, strict=True)
    quantity: int = Field(default=1, ge=1, le=99, strict=True)


class CheckoutInput(BaseModel):
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(min_length=1, max_length=80)
    phone: str = Field(min_length=9, max_length=24)
    wilaya: str = Field(min_length=1, max_length=100)
    municipality: str = Field(min_length=1, max_length=100)
    address: str = Field(default="", max_length=260)
    customer_note: str = Field(default="", max_length=1000)
    checkout_nonce: str = Field(min_length=20, max_length=100)

    @field_validator("first_name", "last_name", "wilaya", "municipality", mode="before")
    @classmethod
    def trim_required(cls, value: object) -> str:
        return str(value or "").strip()

    @field_validator("address", "customer_note", mode="before")
    @classmethod
    def trim_optional(cls, value: object) -> str:
        return str(value or "").strip()


class CategoryInput(BaseModel):
    name_ar: str = Field(default="", max_length=120)
    name_latin: str = Field(default="", max_length=120)
    # Legacy API alias retained for existing integrations; the admin UI has no French-only field.
    name_fr: str = Field(default="", max_length=120)
    description: str = Field(default="", max_length=1000)
    sort_order: int = Field(default=0, ge=0, le=10000)

    @field_validator("name_ar", "name_latin", "name_fr", "description", mode="before")
    @classmethod
    def trim_text(cls, value: object) -> str:
        return str(value or "").strip()

    @model_validator(mode="after")
    def fill_legacy_names(self):
        if not self.name_latin:
            self.name_latin = self.name_fr or self.name_ar
        if not self.name_ar:
            self.name_ar = self.name_latin
        if not self.name_ar or not self.name_latin:
            raise ValueError("category_name_required")
        return self


class BrandInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> str:
        return str(value or "").strip()


class OfferInput(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(default="", max_length=2000)
    discount_type: str = Field(pattern="^(percent|fixed)$")
    discount_value: str = Field(min_length=1, max_length=24)
    starts_at: str | None = Field(default=None, max_length=40)
    ends_at: str | None = Field(default=None, max_length=40)
    product_ids: list[StrictInt] = Field(default_factory=list, max_length=100)
    category_id: StrictInt | None = None
    is_flash_deal: bool = False
    is_active: bool = True

    @field_validator("title", "description", mode="before")
    @classmethod
    def trim_text(cls, value: object) -> str:
        return str(value or "").strip()

    @field_validator("product_ids")
    @classmethod
    def unique_product_ids(cls, values: list[int]) -> list[int]:
        return list(dict.fromkeys(values))

    @field_validator("category_id")
    @classmethod
    def valid_category_id(cls, value: int | None) -> int | None:
        if value is not None and value <= 0:
            raise ValueError("Invalid category")
        return value


class CampaignInput(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(default="", max_length=3000)
    banner_path: str = Field(default="", max_length=260)
    campaign_type: str = Field(default="custom", pattern="^(ramadan|back_to_school|summer|black_friday|year_end|custom)$")
    starts_at: str | None = Field(default=None, max_length=40)
    ends_at: str | None = Field(default=None, max_length=40)
    product_ids: list[StrictInt] = Field(default_factory=list, max_length=100)
    is_active: bool = True

    @field_validator("title", "description", "banner_path", mode="before")
    @classmethod
    def trim_text(cls, value: object) -> str:
        return str(value or "").strip()

    @field_validator("product_ids")
    @classmethod
    def unique_campaign_product_ids(cls, values: list[int]) -> list[int]:
        return list(dict.fromkeys(values))


class BundleInput(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(default="", max_length=3000)
    bundle_price: str = Field(min_length=1, max_length=24)
    product_ids: list[StrictInt] = Field(min_length=2, max_length=100)
    is_active: bool = True

    @field_validator("title", "description", "bundle_price", mode="before")
    @classmethod
    def trim_text(cls, value: object) -> str:
        return str(value or "").strip()

    @field_validator("product_ids")
    @classmethod
    def unique_product_ids(cls, values: list[int]) -> list[int]:
        unique = list(dict.fromkeys(values))
        if len(unique) < 2:
            raise ValueError("A bundle must contain at least two different products.")
        return unique


class OrderStatusInput(BaseModel):
    status: str = Field(pattern="^(confirmed|cancelled)$")


class OrderInternalNoteInput(BaseModel):
    internal_note: str = Field(default="", max_length=3000)

    @field_validator("internal_note", mode="before")
    @classmethod
    def trim_internal_note(cls, value: object) -> str:
        return str(value or "").strip()


class BlogPostInput(BaseModel):
    title: str = Field(min_length=3, max_length=220)
    slug: str = Field(min_length=3, max_length=240)
    excerpt: str = Field(default="", max_length=500)
    content: str = Field(min_length=30, max_length=30000)
    cover_image: str = Field(default="", max_length=260)
    meta_title: str = Field(default="", max_length=180)
    meta_description: str = Field(default="", max_length=320)
    is_published: bool = False

    @field_validator("title", "slug", "excerpt", "content", "cover_image", "meta_title", "meta_description", mode="before")
    @classmethod
    def trim_blog_fields(cls, value: object) -> str:
        return str(value or "").strip()


class HomePageSettingsInput(BaseModel):
    featured_product_ids: list[StrictInt] = Field(default_factory=list, max_length=24)
    featured_mode: str = Field(default="auto", pattern="^(auto|manual)$")
    recommended_mode: str = Field(default="auto", pattern="^(auto|manual)$")
    recommended_product_ids: list[StrictInt] = Field(default_factory=list, max_length=24)

    @field_validator("featured_product_ids", "recommended_product_ids")
    @classmethod
    def unique_home_product_ids(cls, values: list[int]) -> list[int]:
        unique = list(dict.fromkeys(values))
        if any(value <= 0 for value in unique):
            raise ValueError("invalid_product_id")
        return unique
