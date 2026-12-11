import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.datetime_utils import ensure_utc
from app.models.appointment import Appointment
from app.models.availability import AvailabilityRule
from app.models.enums import AppointmentStatus
from app.models.service import Service
from app.models.user import User
from app.schemas.availability import (
    AvailabilityRuleCreateRequest,
    AvailableSlot,
    AvailableSlotsResponse,
)
from app.services.business_service import assert_business_owner, get_business_or_404


def create_availability_rule(
    db: Session,
    business_id: uuid.UUID,
    user: User,
    payload: AvailabilityRuleCreateRequest,
) -> AvailabilityRule:
    business = get_business_or_404(db, business_id)
    assert_business_owner(business, user)

    overlapping_rule = db.scalar(
        select(AvailabilityRule).where(
            AvailabilityRule.business_id == business.id,
            AvailabilityRule.day_of_week == payload.day_of_week,
            AvailabilityRule.is_active.is_(True),
            AvailabilityRule.start_time < payload.end_time,
            AvailabilityRule.end_time > payload.start_time,
        )
    )
    if overlapping_rule is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Availability rule overlaps with an existing active window for that day.",
        )

    rule = AvailabilityRule(
        business_id=business.id,
        day_of_week=payload.day_of_week,
        start_time=payload.start_time,
        end_time=payload.end_time,
        slot_interval_minutes=payload.slot_interval_minutes,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


def list_availability_rules(db: Session, business_id: uuid.UUID) -> list[AvailabilityRule]:
    get_business_or_404(db, business_id)
    stmt = (
        select(AvailabilityRule)
        .where(
            AvailabilityRule.business_id == business_id,
            AvailabilityRule.is_active.is_(True),
        )
        .order_by(AvailabilityRule.day_of_week.asc(), AvailabilityRule.start_time.asc())
    )
    return list(db.scalars(stmt).all())


def delete_availability_rule(
    db: Session,
    business_id: uuid.UUID,
    rule_id: uuid.UUID,
    user: User,
) -> None:
    business = get_business_or_404(db, business_id)
    assert_business_owner(business, user)

    rule = db.scalar(
        select(AvailabilityRule).where(
            AvailabilityRule.id == rule_id,
            AvailabilityRule.business_id == business.id,
        )
    )
    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Availability rule not found.",
        )

    db.delete(rule)
    db.commit()


def get_available_slots(
    db: Session,
    business_id: uuid.UUID,
    service_id: uuid.UUID,
    target_date: date,
    *,
    now_utc: datetime | None = None,
) -> AvailableSlotsResponse:
    """Compute available booking slots for a service on a given local business date."""
    business = get_business_or_404(db, business_id)
    if not business.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Business is inactive.",
        )

    service = db.scalar(
        select(Service).where(
            Service.id == service_id,
            Service.business_id == business.id,
            Service.is_active.is_(True),
        )
    )
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active service not found for this business.",
        )

    business_tz = ZoneInfo(business.timezone)
    day_of_week = target_date.weekday()
    rules = list(
        db.scalars(
            select(AvailabilityRule)
            .where(
                AvailabilityRule.business_id == business.id,
                AvailabilityRule.day_of_week == day_of_week,
                AvailabilityRule.is_active.is_(True),
            )
            .order_by(AvailabilityRule.start_time.asc())
        ).all()
    )

    if not rules:
        return AvailableSlotsResponse(
            business_id=business.id,
            service_id=service.id,
            date=target_date,
            timezone=business.timezone,
            service_duration_minutes=service.duration_minutes,
            slots=[],
        )

    windows_utc: list[tuple[datetime, datetime, int]] = []
    for rule in rules:
        local_start = datetime.combine(target_date, rule.start_time, tzinfo=business_tz)
        local_end = datetime.combine(target_date, rule.end_time, tzinfo=business_tz)
        windows_utc.append(
            (local_start.astimezone(UTC), local_end.astimezone(UTC), rule.slot_interval_minutes)
        )

    earliest_utc = min(w[0] for w in windows_utc)
    latest_utc = max(w[1] for w in windows_utc)

    booked = list(
        db.scalars(
            select(Appointment).where(
                Appointment.business_id == business.id,
                Appointment.status == AppointmentStatus.CONFIRMED.value,
                Appointment.starts_at < latest_utc,
                Appointment.ends_at > earliest_utc,
            )
        ).all()
    )
    booked_ranges = [(ensure_utc(a.starts_at), ensure_utc(a.ends_at)) for a in booked]

    reference_now = ensure_utc(now_utc) if now_utc is not None else datetime.now(UTC)
    duration = timedelta(minutes=service.duration_minutes)
    slots: list[AvailableSlot] = []

    for window_start, window_end, interval_minutes in windows_utc:
        step = timedelta(minutes=interval_minutes)
        cursor = window_start
        while cursor + duration <= window_end:
            candidate_start = cursor
            candidate_end = cursor + duration
            cursor += step

            if candidate_start <= reference_now:
                continue

            has_conflict = any(
                existing_start < candidate_end and existing_end > candidate_start
                for existing_start, existing_end in booked_ranges
            )
            if has_conflict:
                continue

            slots.append(
                AvailableSlot(
                    starts_at_utc=candidate_start,
                    ends_at_utc=candidate_end,
                    starts_at_local=candidate_start.astimezone(business_tz),
                    ends_at_local=candidate_end.astimezone(business_tz),
                )
            )

    return AvailableSlotsResponse(
        business_id=business.id,
        service_id=service.id,
        date=target_date,
        timezone=business.timezone,
        service_duration_minutes=service.duration_minutes,
        slots=slots,
    )
