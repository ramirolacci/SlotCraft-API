import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AvailabilityRuleCreateRequest(BaseModel):
    day_of_week: int = Field(
        ge=0,
        le=6,
        description="Day of week where 0 = Monday and 6 = Sunday.",
        examples=[0],
    )
    start_time: time = Field(examples=["09:00:00"])
    end_time: time = Field(examples=["18:00:00"])
    slot_interval_minutes: int = Field(default=30, ge=5, le=120, examples=[30])

    @model_validator(mode="after")
    def _validate_time_range(self) -> "AvailabilityRuleCreateRequest":
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be strictly after start_time.")
        return self


class AvailabilityRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    day_of_week: int
    start_time: time
    end_time: time
    slot_interval_minutes: int
    is_active: bool
    created_at: datetime


class AvailableSlot(BaseModel):
    starts_at_utc: datetime
    ends_at_utc: datetime
    starts_at_local: datetime
    ends_at_local: datetime


class AvailableSlotsResponse(BaseModel):
    business_id: uuid.UUID
    service_id: uuid.UUID
    date: date
    timezone: str
    service_duration_minutes: int
    slots: list[AvailableSlot]
