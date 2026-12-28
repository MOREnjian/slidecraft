from fastapi import APIRouter

from slidecraft_backend.api.routes.artifacts import router as artifacts_router
from slidecraft_backend.api.routes.health import router as health_router
from slidecraft_backend.api.routes.outlines import router as outlines_router
from slidecraft_backend.api.routes.presentations import router as presentations_router
from slidecraft_backend.api.routes.slides import router as slides_router
from slidecraft_backend.api.routes.tasks import router as tasks_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(outlines_router)
api_router.include_router(tasks_router)
api_router.include_router(presentations_router)
api_router.include_router(slides_router)
api_router.include_router(artifacts_router)
