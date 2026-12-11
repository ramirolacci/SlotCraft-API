from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.auth_service import authenticate_user, register_user

router = APIRouter(prefix="/auth", tags=["Autenticación"])


def _build_token_response(user: User, settings: Settings) -> TokenResponse:
    token = create_access_token(
        subject=str(user.id),
        role=user.role,
        settings=settings,
    )
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un nuevo usuario",
    description="Crea una cuenta 'client' u 'owner' con contraseña hasheada mediante Argon2id.",
)
def register(
    payload: UserRegisterRequest,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    return register_user(db=db, payload=payload)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Iniciar sesión (JSON)",
    description="Autentica con email y contraseña y devuelve un token JWT Bearer.",
)
def login(
    payload: UserLoginRequest,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenResponse:
    user = authenticate_user(db=db, email=payload.email, password=payload.password)
    return _build_token_response(user=user, settings=settings)


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="Obtener token OAuth2 (Swagger / Scalar)",
    description="Flujo OAuth2 form-encoded utilizado por el botón Authorize de la documentación.",
)
def login_oauth2_form(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenResponse:
    user = authenticate_user(db=db, email=form_data.username, password=form_data.password)
    return _build_token_response(user=user, settings=settings)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Obtener perfil del usuario autenticado",
    description="Devuelve los datos del usuario asociado al token JWT actual.",
)
def read_current_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    return current_user
