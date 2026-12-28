from typing import Annotated

from fastapi import Depends

from slidecraft_backend.config import Settings, get_settings
from slidecraft_backend.persistence.database import Database, get_database
from slidecraft_backend.providers.base import LLMProvider, ProviderNotConfiguredError
from slidecraft_backend.providers.deepseek import DeepSeekProvider
from slidecraft_backend.providers.fake import FakeProvider
from slidecraft_backend.services.artifact_service import ArtifactService
from slidecraft_backend.services.export_service import ExportService
from slidecraft_backend.services.generation_service import GenerationOrchestrator
from slidecraft_backend.services.outline_service import OutlineService
from slidecraft_backend.services.presentation_service import PresentationService
from slidecraft_backend.services.slide_service import SlideService
from slidecraft_backend.services.task_service import TaskService


def get_llm_provider(
    settings: Annotated[Settings, Depends(get_settings)],
) -> LLMProvider:
    if settings.llm_provider == "fake":
        return FakeProvider()
    if settings.llm_provider == "deepseek":
        return DeepSeekProvider(
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
            model=settings.deepseek_model,
            timeout_seconds=settings.deepseek_timeout_seconds,
        )
    raise ProviderNotConfiguredError(f"不支持的模型 Provider：{settings.llm_provider}")


def get_outline_service(
    provider: Annotated[LLMProvider, Depends(get_llm_provider)],
) -> OutlineService:
    return OutlineService(provider)


def get_task_service(
    database: Annotated[Database, Depends(get_database)],
) -> TaskService:
    return TaskService(database)


def get_presentation_service(
    database: Annotated[Database, Depends(get_database)],
) -> PresentationService:
    return PresentationService(database)


def get_artifact_service(
    database: Annotated[Database, Depends(get_database)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ArtifactService:
    return ArtifactService(database, settings.artifact_storage_dir)


def get_slide_service(
    provider: Annotated[LLMProvider, Depends(get_llm_provider)],
    database: Annotated[Database, Depends(get_database)],
) -> SlideService:
    return SlideService(provider=provider, database=database)


def get_export_service(
    database: Annotated[Database, Depends(get_database)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ExportService:
    return ExportService(database, settings.artifact_storage_dir)


def get_generation_orchestrator(
    provider: Annotated[LLMProvider, Depends(get_llm_provider)],
    database: Annotated[Database, Depends(get_database)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> GenerationOrchestrator:
    return GenerationOrchestrator(
        provider=provider,
        database=database,
        artifact_storage_dir=settings.artifact_storage_dir,
    )
