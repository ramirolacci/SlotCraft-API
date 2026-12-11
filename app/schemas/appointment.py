import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _require_timezone_aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(
            "Datetime must include timezone information (e.g. '2026-12-14T12:00:00Z' "
            "or '2026-12-14T09:00:00-03:00')."
        )
    return value


class AppointmentCreateRequest(BaseModel):
    service_id: uuid.UUID
    starts_at: datetime = Field(
        description="Timezone-aware start datetime (ISO-8601).",
        examples=["2026-12-14T09:00:00-03:00"],
    )
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("starts_at")
    @classmethod
    def _validate_tz(cls, value: datetime) -> datetime:
        return _require_timezone_aware(value)


class AppointmentCancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class AppointmentRescheduleRequest(BaseModel):
    starts_at: datetime = Field(
        description="New timezone-aware start datetime (ISO-8601).",
        examples=["2026-12-14T10:30:00-03:00"],
    )

    @field_validator("starts_at")
    @classmethod
    def _validate_tz(cls, value: datetime) -> datetime:
        return _require_timezone_aware(value)


class AppointmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    service_id: uuid.UUID
    client_id: uuid.UUID
    starts_at: datetime
    ends_at: datetime
    status: str
    notes: str | None
    cancellation_reason: str | None
    cancelled_at: datetime | None
    created_at: datetime
    updated_at: datetime
