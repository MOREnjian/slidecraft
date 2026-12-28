from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from slidecraft_backend.api.router import api_router
from slidecraft_backend.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="SlideCraft presentation generation API",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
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
