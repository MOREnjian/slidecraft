from typing import Annotated

from fastapi import Depends

from slidecraft_backend.config import Settings, get_settings
from slidecraft_backend.providers.base import LLMProvider, ProviderNotConfiguredError
from slidecraft_backend.providers.deepseek import DeepSeekProvider
from slidecraft_backend.providers.fake import FakeProvider
from slidecraft_backend.services.outline_service import OutlineService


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
