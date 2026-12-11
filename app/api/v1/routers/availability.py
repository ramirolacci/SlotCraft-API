import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.availability import AvailabilityRule
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.availability import (
    AvailabilityRuleCreateRequest,
    AvailabilityRuleResponse,
    AvailableSlotsResponse,
)
from app.services import availability_service

router = APIRouter(prefix="/businesses", tags=["Availability & Slots"])

OwnerOrAdmin = Annotated[User, Depends(require_roles(UserRole.OWNER, UserRole.ADMIN))]


@router.post(
    "/{business_id}/availability",
    response_model=AvailabilityRuleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a weekly availability window",
)
def create_availability_rule(
    business_id: uuid.UUID,
    payload: AvailabilityRuleCreateRequest,
    current_user: OwnerOrAdmin,
    db: Annotated[Session, Depends(get_db)],
) -> AvailabilityRule:
    return availability_service.create_availability_rule(
        db=db,
        business_id=business_id,
        user=current_user,
        payload=payload,
    )


@router.get(
    "/{business_id}/availability",
    response_model=list[AvailabilityRuleResponse],
    summary="List weekly availability windows",
)
def list_availability_rules(
    business_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
) -> list[AvailabilityRule]:
    return availability_service.list_availability_rules(db=db, business_id=business_id)


@router.delete(
    "/{business_id}/availability/{rule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an availability window",
)
def delete_availability_rule(
    business_id: uuid.UUID,
    rule_id: uuid.UUID,
    current_user: OwnerOrAdmin,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    availability_service.delete_availability_rule(
        db=db,
        business_id=business_id,
        rule_id=rule_id,
        user=current_user,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{business_id}/slots",
    response_model=AvailableSlotsResponse,
    summary="Get available booking slots",
    description=(
        "Calculates open time slots for a specific service and date in the business's "
        "local timezone, returning both UTC and local timestamps."
    ),
)
def get_available_slots(
    business_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    service_id: Annotated[uuid.UUID, Query(description="ID of the service to book.")],
    target_date: Annotated[
        date,
        Query(alias="date", description="Target date (YYYY-MM-DD) in business TZ."),
    ],
) -> AvailableSlotsResponse:
    return availability_service.get_available_slots(
        db=db,
        business_id=business_id,
        service_id=service_id,
        target_date=target_date,
    )
