import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import portal
from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.core.middleware import RateLimitMiddleware, RequestContextMiddleware
from app.core.rate_limit import SlidingWindowRateLimiter

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    logger.info(
        "Starting %s v%s [%s]",
        settings.app_name,
        settings.app_version,
        settings.environment,
    )
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory for creating a configured FastAPI instance."""
    resolved_settings = settings or get_settings()
    setup_logging(debug=resolved_settings.debug)

    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        description=(
            "API REST multi-negocio para gestión de turnos y reservas. "
            "Incluye servicios, reglas de disponibilidad semanal, cálculo dinámico de slots en UTC "
            "y reservas protegidas contra doble turno bajo concurrencia."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings

    # Middleware execution order: last added runs outermost.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if resolved_settings.rate_limit_enabled:
        limiter = SlidingWindowRateLimiter(
            max_requests=resolved_settings.rate_limit_requests,
            window_seconds=resolved_settings.rate_limit_window_seconds,
        )
        app.add_middleware(
            RateLimitMiddleware,
            limiter=limiter,
            exempt_prefixes=(f"{resolved_settings.api_v1_prefix}/health",),
        )

    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)
    app.include_router(portal.router)
    app.include_router(api_router, prefix=resolved_settings.api_v1_prefix)

    return app


app = create_app()
