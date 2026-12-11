import re
import unicodedata
import uuid
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator


def validate_iana_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Invalid IANA timezone: '{value}'.") from exc
    return value


def normalize_slug(value: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.strip().lower()).strip("-")
    if len(slug) < 2:
        raise ValueError("Slug must contain at least 2 alphanumeric characters.")
    return slug


class BusinessCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=140, examples=["Barbería Don Carlos"])
    slug: str | None = Field(
        default=None,
        min_length=2,
        max_length=140,
        examples=["barberia-don-carlos"],
        description="URL-friendly unique identifier. Auto-generated from name if omitted.",
    )
    description: str | None = Field(default=None, max_length=1000)
    timezone: str = Field(
        default="America/Argentina/Buenos_Aires",
        max_length=64,
        description="IANA timezone identifier.",
    )
    cancellation_notice_hours: int = Field(default=2, ge=0, le=168)

    @field_validator("timezone")
    @classmethod
    def _check_timezone(cls, value: str) -> str:
        return validate_iana_timezone(value)

    @field_validator("slug")
    @classmethod
    def _check_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_slug(value)


class BusinessUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=140)
    description: str | None = Field(default=None, max_length=1000)
    timezone: str | None = Field(default=None, max_length=64)
    cancellation_notice_hours: int | None = Field(default=None, ge=0, le=168)
    is_active: bool | None = None

    @field_validator("timezone")
    @classmethod
    def _check_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_iana_timezone(value)


class BusinessResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_id: uuid.UUID
    name: str
    slug: str
    description: str | None
    timezone: str
    cancellation_notice_hours: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ServiceCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120, examples=["Corte + Barba"])
    description: str | None = Field(default=None, max_length=1000)
    duration_minutes: int = Field(ge=5, le=480, examples=[45])
    price: Decimal = Field(
        ge=Decimal("0.00"),
        max_digits=10,
        decimal_places=2,
        examples=["15000.00"],
    )
    currency: str = Field(default="ARS", min_length=3, max_length=3, examples=["ARS"])

    @field_validator("currency")
    @classmethod
    def _upper_currency(cls, value: str) -> str:
        return value.strip().upper()


class ServiceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    price: Decimal | None = Field(default=None, ge=Decimal("0.00"), max_digits=10, decimal_places=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    is_active: bool | None = None

    @field_validator("currency")
    @classmethod
    def _upper_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip().upper()


class ServiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    name: str
    description: str | None
    duration_minutes: int
    price: Decimal
    currency: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
