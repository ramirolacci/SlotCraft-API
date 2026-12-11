import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.datetime_utils import ensure_utc
from app.models.appointment import Appointment
from app.models.availability import AvailabilityRule
from app.models.business import Business
from app.models.enums import AppointmentStatus, UserRole
from app.models.service import Service
from app.models.user import User
from app.schemas.appointment import (
    AppointmentCancelRequest,
    AppointmentCreateRequest,
    AppointmentRescheduleRequest,
)


def _lock_business(db: Session, business_id: uuid.UUID) -> Business:
    """Lock the business row on PostgreSQL to serialize concurrent bookings."""
    stmt = select(Business).where(Business.id == business_id)
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    business = db.scalar(stmt)
    if business is None or not business.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active business not found.",
        )
    return business


def _validate_slot_within_availability(
    db: Session,
    business: Business,
    starts_at_utc: datetime,
    ends_at_utc: datetime,
) -> None:
    business_tz = ZoneInfo(business.timezone)
    local_start = starts_at_utc.astimezone(business_tz)
    local_end = ends_at_utc.astimezone(business_tz)

    if local_start.date() != local_end.date():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Appointment cannot span across multiple local calendar days.",
        )

    rules = list(
        db.scalars(
            select(AvailabilityRule).where(
                AvailabilityRule.business_id == business.id,
                AvailabilityRule.day_of_week == local_start.weekday(),
                AvailabilityRule.is_active.is_(True),
            )
        ).all()
    )

    for rule in rules:
        window_start_utc = datetime.combine(
            local_start.date(), rule.start_time, tzinfo=business_tz
        ).astimezone(UTC)
        window_end_utc = datetime.combine(
            local_start.date(), rule.end_time, tzinfo=business_tz
        ).astimezone(UTC)

        if starts_at_utc >= window_start_utc and ends_at_utc <= window_end_utc:
            offset_seconds = int((starts_at_utc - window_start_utc).total_seconds())
            interval_seconds = rule.slot_interval_minutes * 60
            if offset_seconds % interval_seconds == 0:
                return
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Start time must align with the business slot interval "
                    f"({rule.slot_interval_minutes} minutes)."
                ),
            )

    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail="Requested time falls outside the business's configured availability.",
    )


def _assert_no_overlap(
    db: Session,
    business_id: uuid.UUID,
    starts_at_utc: datetime,
    ends_at_utc: datetime,
    *,
    exclude_appointment_id: uuid.UUID | None = None,
) -> None:
    stmt = select(Appointment).where(
        Appointment.business_id == business_id,
        Appointment.status == AppointmentStatus.CONFIRMED.value,
        Appointment.starts_at < ends_at_utc,
        Appointment.ends_at > starts_at_utc,
    )
    if exclude_appointment_id is not None:
        stmt = stmt.where(Appointment.id != exclude_appointment_id)

    conflict = db.scalar(stmt)
    if conflict is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The requested time slot is already booked.",
        )


def _is_manager(business: Business, user: User) -> bool:
    return user.role == UserRole.ADMIN.value or business.owner_id == user.id


def _get_appointment_with_access(
    db: Session,
    appointment_id: uuid.UUID,
    user: User,
) -> tuple[Appointment, Business]:
    appointment = db.get(Appointment, appointment_id)
    if appointment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found.",
        )

    business = db.get(Business, appointment.business_id)
    if business is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated business not found.",
        )

    if appointment.client_id != user.id and not _is_manager(business, user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this appointment.",
        )

    return appointment, business


def _enforce_notice_window(
    appointment: Appointment,
    business: Business,
    user: User,
    now_utc: datetime,
    action: str,
) -> None:
    if _is_manager(business, user):
        return

    min_notice = timedelta(hours=business.cancellation_notice_hours)
    if ensure_utc(appointment.starts_at) - now_utc < min_notice:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Cannot {action} within {business.cancellation_notice_hours} hour(s) "
                f"of the appointment start time."
            ),
        )


def create_appointment(
    db: Session,
    business_id: uuid.UUID,
    client_user: User,
    payload: AppointmentCreateRequest,
    *,
    now_utc: datetime | None = None,
) -> Appointment:
    reference_now = ensure_utc(now_utc) if now_utc is not None else datetime.now(UTC)
    starts_at_utc = ensure_utc(payload.starts_at)

    if starts_at_utc <= reference_now:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Appointment start time must be in the future.",
        )

    business = _lock_business(db, business_id)

    service = db.scalar(
        select(Service).where(
            Service.id == payload.service_id,
            Service.business_id == business.id,
            Service.is_active.is_(True),
        )
    )
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active service not found for this business.",
        )

    ends_at_utc = starts_at_utc + timedelta(minutes=service.duration_minutes)

    _validate_slot_within_availability(db, business, starts_at_utc, ends_at_utc)
    _assert_no_overlap(db, business.id, starts_at_utc, ends_at_utc)

    appointment = Appointment(
        business_id=business.id,
        service_id=service.id,
        client_id=client_user.id,
        starts_at=starts_at_utc,
        ends_at=ends_at_utc,
        status=AppointmentStatus.CONFIRMED.value,
        notes=payload.notes,
    )
    db.add(appointment)
    db.commit()
    db.refresh(appointment)
    return appointment


def list_appointments(
    db: Session,
    user: User,
    *,
    business_id: uuid.UUID | None = None,
    status_filter: AppointmentStatus | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[Appointment]:
    stmt = select(Appointment)

    if business_id is not None:
        business = db.get(Business, business_id)
        if business is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Business not found.",
            )
        if not _is_manager(business, user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the business owner can list all appointments for a business.",
            )
        stmt = stmt.where(Appointment.business_id == business.id)
    elif user.role == UserRole.OWNER.value:
        owned_business_ids = select(Business.id).where(Business.owner_id == user.id)
        stmt = stmt.where(
            (Appointment.business_id.in_(owned_business_ids))
            | (Appointment.client_id == user.id)
        )
    elif user.role != UserRole.ADMIN.value:
        stmt = stmt.where(Appointment.client_id == user.id)

    if status_filter is not None:
        stmt = stmt.where(Appointment.status == status_filter.value)

    stmt = stmt.order_by(Appointment.starts_at.asc()).offset(offset).limit(limit)
    return list(db.scalars(stmt).all())


def get_appointment(
    db: Session,
    appointment_id: uuid.UUID,
    user: User,
) -> Appointment:
    appointment, _ = _get_appointment_with_access(db, appointment_id, user)
    return appointment


def cancel_appointment(
    db: Session,
    appointment_id: uuid.UUID,
    user: User,
    payload: AppointmentCancelRequest,
    *,
    now_utc: datetime | None = None,
) -> Appointment:
    appointment, business = _get_appointment_with_access(db, appointment_id, user)

    if appointment.status != AppointmentStatus.CONFIRMED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel an appointment with status '{appointment.status}'.",
        )

    reference_now = ensure_utc(now_utc) if now_utc is not None else datetime.now(UTC)
    _enforce_notice_window(appointment, business, user, reference_now, action="cancel")

    appointment.status = AppointmentStatus.CANCELLED.value
    appointment.cancellation_reason = payload.reason
    appointment.cancelled_at = reference_now
    db.commit()
    db.refresh(appointment)
    return appointment


def reschedule_appointment(
    db: Session,
    appointment_id: uuid.UUID,
    user: User,
    payload: AppointmentRescheduleRequest,
    *,
    now_utc: datetime | None = None,
) -> Appointment:
    appointment, business = _get_appointment_with_access(db, appointment_id, user)

    if appointment.status != AppointmentStatus.CONFIRMED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot reschedule an appointment with status '{appointment.status}'.",
        )

    reference_now = ensure_utc(now_utc) if now_utc is not None else datetime.now(UTC)
    _enforce_notice_window(appointment, business, user, reference_now, action="reschedule")

    new_starts_at_utc = ensure_utc(payload.starts_at)
    if new_starts_at_utc <= reference_now:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="New appointment start time must be in the future.",
        )

    locked_business = _lock_business(db, business.id)
    service = db.get(Service, appointment.service_id)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated service not found.",
        )

    new_ends_at_utc = new_starts_at_utc + timedelta(minutes=service.duration_minutes)

    _validate_slot_within_availability(db, locked_business, new_starts_at_utc, new_ends_at_utc)
    _assert_no_overlap(
        db,
        locked_business.id,
        new_starts_at_utc,
        new_ends_at_utc,
        exclude_appointment_id=appointment.id,
    )

    appointment.starts_at = new_starts_at_utc
    appointment.ends_at = new_ends_at_utc
    db.commit()
    db.refresh(appointment)
    return appointment
