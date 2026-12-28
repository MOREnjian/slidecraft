from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from slidecraft_backend.api.errors import application_error_handler
from slidecraft_backend.api.router import api_router
from slidecraft_backend.config import get_settings
from slidecraft_backend.domain.errors import ApplicationError
from slidecraft_backend.persistence.database import get_database
from slidecraft_backend.services.task_service import TaskService


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    database = get_database()
    database.create_schema()
    TaskService(database).mark_running_tasks_interrupted()
    application.state.database = database
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="SlideCraft presentation generation API",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_exception_handler(ApplicationError, application_error_handler)
    application.include_router(api_router, prefix=settings.api_prefix)

    @application.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
        }

    return application


app = create_app()


def run() -> None:
    import uvicorn

    uvicorn.run(
        "slidecraft_backend.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )
