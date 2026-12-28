from fastapi import APIRouter

from slidecraft_backend.api.routes.health import router as health_router
from slidecraft_backend.api.routes.outlines import router as outlines_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(outlines_router)
