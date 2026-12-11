from fastapi import APIRouter

from app.api.v1.routers import appointments, auth, availability, businesses, health

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(businesses.router)
api_router.include_router(availability.router)
api_router.include_router(appointments.router)
