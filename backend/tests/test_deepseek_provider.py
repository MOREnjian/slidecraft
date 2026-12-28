import json
from typing import Any

import httpx
import pytest

from slidecraft_backend.domain.outline import PresentationOutline
from slidecraft_backend.providers.base import (
    LLMResponseValidationError,
    ProviderAuthenticationError,
    ProviderConnectionError,
    ProviderInsufficientBalanceError,
    ProviderNotConfiguredError,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderTimeoutError,
)
from slidecraft_backend.providers.deepseek import DeepSeekProvider
from tests.test_outline_schema import outline_payload


def completion_response(
    content: str,
    *,
    status_code: int = 200,
) -> httpx.Response:
    request = httpx.Request("POST", "https://api.deepseek.com/chat/completions")
    return httpx.Response(
        status_code=status_code,
        request=request,
        json={
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": content,
                    }
                }
            ]
        },
    )


@pytest.mark.asyncio
async def test_deepseek_provider_returns_validated_outline() -> None:
    captured: dict[str, Any] = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers["Authorization"]
        captured["payload"] = json.loads(request.content)
        return completion_response(json.dumps(outline_payload(), ensure_ascii=False))

    provider = DeepSeekProvider(
        api_key="unit-test-key",
        base_url="https://api.deepseek.com",
        model="deepseek-chat",
        transport=httpx.MockTransport(handler),
    )

    outline = await provider.generate_structured(
        system_prompt="只生成大纲",
        user_prompt="生成三页大纲",
        response_model=PresentationOutline,
    )

    assert isinstance(outline, PresentationOutline)
    assert len(outline.slides) == 3
    assert captured["url"] == "https://api.deepseek.com/chat/completions"
    assert captured["authorization"] == "Bearer unit-test-key"
    assert captured["payload"]["model"] == "deepseek-chat"
    assert captured["payload"]["response_format"] == {"type": "json_object"}
    assert captured["payload"]["stream"] is False
    assert "JSON Schema" in captured["payload"]["messages"][0]["content"]


@pytest.mark.asyncio
async def test_deepseek_provider_requires_api_key() -> None:
    provider = DeepSeekProvider(
        api_key=None,
        base_url="https://api.deepseek.com",
        model="deepseek-chat",
    )

    with pytest.raises(ProviderNotConfiguredError):
        await provider.generate_structured(
            system_prompt="system",
            user_prompt="user",
            response_model=PresentationOutline,
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("content", ["not json", "{}", '{"slides": []}'])
async def test_deepseek_provider_rejects_invalid_response_content(
    content: str,
) -> None:
    async def handler(_: httpx.Request) -> httpx.Response:
        return completion_response(content)

    provider = DeepSeekProvider(
        api_key="unit-test-key",
        base_url="https://api.deepseek.com",
        model="deepseek-chat",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(LLMResponseValidationError):
        await provider.generate_structured(
            system_prompt="system",
            user_prompt="user",
            response_model=PresentationOutline,
        )


@pytest.mark.asyncio
async def test_deepseek_provider_maps_http_error_without_leaking_body() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            429,
            request=request,
            json={"error": {"message": "provider body should not be returned"}},
        )

    provider = DeepSeekProvider(
        api_key="unit-test-key",
        base_url="https://api.deepseek.com",
        model="deepseek-chat",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(ProviderRateLimitError) as exc_info:
        await provider.generate_structured(
            system_prompt="system",
            user_prompt="user",
            response_model=PresentationOutline,
        )

    assert "provider body" not in exc_info.value.message
    assert "unit-test-key" not in exc_info.value.message


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "exception", "code"),
    [
        (401, ProviderAuthenticationError, "LLM_AUTH_FAILED"),
        (402, ProviderInsufficientBalanceError, "LLM_INSUFFICIENT_BALANCE"),
        (500, ProviderRequestError, "LLM_REQUEST_FAILED"),
    ],
)
async def test_deepseek_provider_distinguishes_actionable_http_errors(
    status: int,
    exception: type[Exception],
    code: str,
) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, request=request, json={"secret": "not echoed"})

    provider = DeepSeekProvider(
        api_key="unit-test-key",
        base_url="https://api.deepseek.com",
        model="deepseek-chat",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(exception) as exc_info:
        await provider.generate_structured(
            system_prompt="system",
            user_prompt="user",
            response_model=PresentationOutline,
        )

    assert exc_info.value.code == code
    assert "not echoed" not in exc_info.value.message


@pytest.mark.asyncio
async def test_deepseek_provider_maps_timeout() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    provider = DeepSeekProvider(
        api_key="unit-test-key",
        base_url="https://api.deepseek.com",
        model="deepseek-chat",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(ProviderTimeoutError):
        await provider.generate_structured(
            system_prompt="system",
            user_prompt="user",
            response_model=PresentationOutline,
        )


@pytest.mark.asyncio
async def test_deepseek_provider_maps_connection_failure() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection failed", request=request)

    provider = DeepSeekProvider(
        api_key="unit-test-key",
        base_url="https://api.deepseek.com",
        model="deepseek-chat",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(ProviderConnectionError):
        await provider.generate_structured(
            system_prompt="system",
            user_prompt="user",
            response_model=PresentationOutline,
        )
