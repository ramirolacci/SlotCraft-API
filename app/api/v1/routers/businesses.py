import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.business import Business
from app.models.enums import UserRole
from app.models.service import Service
from app.models.user import User
from app.schemas.business import (
    BusinessCreateRequest,
    BusinessResponse,
    BusinessUpdateRequest,
    ServiceCreateRequest,
    ServiceResponse,
    ServiceUpdateRequest,
)
from app.services import business_service

router = APIRouter(prefix="/businesses", tags=["Negocios y Servicios"])

OwnerOrAdmin = Annotated[User, Depends(require_roles(UserRole.OWNER, UserRole.ADMIN))]


@router.post(
    "",
    response_model=BusinessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear un negocio",
)
def create_business(
    payload: BusinessCreateRequest,
    current_user: OwnerOrAdmin,
    db: Annotated[Session, Depends(get_db)],
) -> Business:
    return business_service.create_business(db=db, owner=current_user, payload=payload)


@router.get(
    "",
    response_model=list[BusinessResponse],
    summary="Listar negocios activos",
)
def list_businesses(
    db: Annotated[Session, Depends(get_db)],
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[Business]:
    return business_service.list_businesses(db=db, search=search, limit=limit, offset=offset)


@router.get(
    "/{business_id}",
    response_model=BusinessResponse,
    summary="Obtener negocio por ID",
)
def get_business(
    business_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
) -> Business:
    return business_service.get_business_or_404(db=db, business_id=business_id)


@router.patch(
    "/{business_id}",
    response_model=BusinessResponse,
    summary="Actualizar un negocio",
)
def update_business(
    business_id: uuid.UUID,
    payload: BusinessUpdateRequest,
    current_user: OwnerOrAdmin,
    db: Annotated[Session, Depends(get_db)],
) -> Business:
    return business_service.update_business(
        db=db,
        business_id=business_id,
        user=current_user,
        payload=payload,
    )


@router.post(
    "/{business_id}/services",
    response_model=ServiceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear un servicio para un negocio",
)
def create_service(
    business_id: uuid.UUID,
    payload: ServiceCreateRequest,
    current_user: OwnerOrAdmin,
    db: Annotated[Session, Depends(get_db)],
) -> Service:
    return business_service.create_service(
        db=db,
        business_id=business_id,
        user=current_user,
        payload=payload,
    )


@router.get(
    "/{business_id}/services",
    response_model=list[ServiceResponse],
    summary="Listar servicios de un negocio",
)
def list_services(
    business_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    include_inactive: bool = Query(default=False),
) -> list[Service]:
    return business_service.list_services(
        db=db,
        business_id=business_id,
        include_inactive=include_inactive,
    )


@router.patch(
    "/{business_id}/services/{service_id}",
    response_model=ServiceResponse,
    summary="Actualizar un servicio",
)
def update_service(
    business_id: uuid.UUID,
    service_id: uuid.UUID,
    payload: ServiceUpdateRequest,
    current_user: OwnerOrAdmin,
    db: Annotated[Session, Depends(get_db)],
) -> Service:
    return business_service.update_service(
        db=db,
        business_id=business_id,
        service_id=service_id,
        user=current_user,
        payload=payload,
    )
