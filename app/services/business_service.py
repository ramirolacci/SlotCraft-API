import uuid

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.business import Business
from app.models.enums import UserRole
from app.models.service import Service
from app.models.user import User
from app.schemas.business import (
    BusinessCreateRequest,
    BusinessUpdateRequest,
    ServiceCreateRequest,
    ServiceUpdateRequest,
    normalize_slug,
)


def get_business_or_404(db: Session, business_id: uuid.UUID) -> Business:
    business = db.get(Business, business_id)
    if business is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Business not found.",
        )
    return business


def assert_business_owner(business: Business, user: User) -> None:
    if user.role != UserRole.ADMIN.value and business.owner_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to manage this business.",
        )


def create_business(db: Session, owner: User, payload: BusinessCreateRequest) -> Business:
    slug = payload.slug or normalize_slug(payload.name)
    existing = db.scalar(select(Business).where(Business.slug == slug))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A business with slug '{slug}' already exists.",
        )

    business = Business(
        owner_id=owner.id,
        name=payload.name.strip(),
        slug=slug,
        description=payload.description,
        timezone=payload.timezone,
        cancellation_notice_hours=payload.cancellation_notice_hours,
    )
    db.add(business)
    db.commit()
    db.refresh(business)
    return business


def list_businesses(
    db: Session,
    *,
    search: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[Business]:
    stmt = select(Business).where(Business.is_active.is_(True))
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(Business.name.ilike(pattern), Business.slug.ilike(pattern)))
    stmt = stmt.order_by(Business.created_at.desc()).offset(offset).limit(limit)
    return list(db.scalars(stmt).all())


def update_business(
    db: Session,
    business_id: uuid.UUID,
    user: User,
    payload: BusinessUpdateRequest,
) -> Business:
    business = get_business_or_404(db, business_id)
    assert_business_owner(business, user)

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str) and field == "name":
            value = value.strip()
        setattr(business, field, value)

    db.commit()
    db.refresh(business)
    return business


def create_service(
    db: Session,
    business_id: uuid.UUID,
    user: User,
    payload: ServiceCreateRequest,
) -> Service:
    business = get_business_or_404(db, business_id)
    assert_business_owner(business, user)

    service = Service(
        business_id=business.id,
        name=payload.name.strip(),
        description=payload.description,
        duration_minutes=payload.duration_minutes,
        price=payload.price,
        currency=payload.currency,
    )
    db.add(service)
    db.commit()
    db.refresh(service)
    return service


def list_services(
    db: Session,
    business_id: uuid.UUID,
    *,
    include_inactive: bool = False,
) -> list[Service]:
    get_business_or_404(db, business_id)
    stmt = select(Service).where(Service.business_id == business_id)
    if not include_inactive:
        stmt = stmt.where(Service.is_active.is_(True))
    stmt = stmt.order_by(Service.name.asc())
    return list(db.scalars(stmt).all())


def update_service(
    db: Session,
    business_id: uuid.UUID,
    service_id: uuid.UUID,
    user: User,
    payload: ServiceUpdateRequest,
) -> Service:
    business = get_business_or_404(db, business_id)
    assert_business_owner(business, user)

    service = db.scalar(
        select(Service).where(Service.id == service_id, Service.business_id == business.id)
    )
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found for this business.",
        )

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str) and field == "name":
            value = value.strip()
        setattr(service, field, value)

    db.commit()
    db.refresh(service)
    return service
