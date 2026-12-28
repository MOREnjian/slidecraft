from collections.abc import Mapping
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

from slidecraft_backend.domain.errors import ApplicationError

StructuredModel = TypeVar("StructuredModel", bound=BaseModel)


class ProviderError(ApplicationError):
    code = "LLM_PROVIDER_ERROR"
    http_status = 502


class ProviderNotConfiguredError(ProviderError):
    code = "LLM_NOT_CONFIGURED"
    http_status = 503


class ProviderTimeoutError(ProviderError):
    code = "LLM_TIMEOUT"


class ProviderConnectionError(ProviderError):
    code = "LLM_UNAVAILABLE"


class ProviderRequestError(ProviderError):
    code = "LLM_REQUEST_FAILED"

    def __init__(self, provider_status: int) -> None:
        self.provider_status = provider_status
        super().__init__(
            f"模型服务返回 HTTP {provider_status}。",
            details={"provider_status": provider_status},
        )


class ProviderAuthenticationError(ProviderError):
    code = "LLM_AUTH_FAILED"
    http_status = 502


class ProviderInsufficientBalanceError(ProviderError):
    code = "LLM_INSUFFICIENT_BALANCE"
    http_status = 402


class ProviderRateLimitError(ProviderError):
    code = "LLM_RATE_LIMITED"
    http_status = 429


class LLMResponseValidationError(ProviderError):
    code = "LLM_INVALID_RESPONSE"


class LLMProvider(Protocol):
    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[StructuredModel],
        context: Mapping[str, Any] | None = None,
    ) -> StructuredModel: ...
