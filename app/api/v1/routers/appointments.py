import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.appointment import Appointment
from app.models.enums import AppointmentStatus
from app.models.user import User
from app.schemas.appointment import (
    AppointmentCancelRequest,
    AppointmentCreateRequest,
    AppointmentRescheduleRequest,
    AppointmentResponse,
)
from app.services import appointment_service

router = APIRouter(tags=["Appointments"])

CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post(
    "/businesses/{business_id}/appointments",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Book an appointment",
    description=(
        "Books a concurrency-safe appointment in UTC after verifying business availability "
        "and preventing overlapping bookings."
    ),
)
def create_appointment(
    business_id: uuid.UUID,
    payload: AppointmentCreateRequest,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Appointment:
    return appointment_service.create_appointment(
        db=db,
        business_id=business_id,
        client_user=current_user,
        payload=payload,
    )


@router.get(
    "/appointments",
    response_model=list[AppointmentResponse],
    summary="List appointments",
    description="Clients see their own bookings; owners see bookings for their businesses.",
)
def list_appointments(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    business_id: Annotated[uuid.UUID | None, Query()] = None,
    status_filter: Annotated[AppointmentStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Appointment]:
    return appointment_service.list_appointments(
        db=db,
        user=current_user,
        business_id=business_id,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/appointments/{appointment_id}",
    response_model=AppointmentResponse,
    summary="Get appointment by ID",
)
def get_appointment(
    appointment_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Appointment:
    return appointment_service.get_appointment(
        db=db,
        appointment_id=appointment_id,
        user=current_user,
    )


@router.post(
    "/appointments/{appointment_id}/cancel",
    response_model=AppointmentResponse,
    summary="Cancel an appointment",
)
def cancel_appointment(
    appointment_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    payload: AppointmentCancelRequest | None = None,
) -> Appointment:
    return appointment_service.cancel_appointment(
        db=db,
        appointment_id=appointment_id,
        user=current_user,
        payload=payload or AppointmentCancelRequest(),
    )


@router.post(
    "/appointments/{appointment_id}/reschedule",
    response_model=AppointmentResponse,
    summary="Reschedule an appointment",
)
def reschedule_appointment(
    appointment_id: uuid.UUID,
    payload: AppointmentRescheduleRequest,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Appointment:
    return appointment_service.reschedule_appointment(
        db=db,
        appointment_id=appointment_id,
        user=current_user,
        payload=payload,
    )
