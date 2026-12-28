import json
from collections.abc import Mapping
from typing import Any

import httpx
from pydantic import SecretStr, ValidationError

from slidecraft_backend.providers.base import (
    LLMResponseValidationError,
    ProviderAuthenticationError,
    ProviderConnectionError,
    ProviderInsufficientBalanceError,
    ProviderNotConfiguredError,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderTimeoutError,
    StructuredModel,
)


class DeepSeekProvider:
    """DeepSeek chat-completions adapter using JSON mode and Pydantic validation."""

    def __init__(
        self,
        *,
        api_key: str | SecretStr | None,
        base_url: str,
        model: str,
        timeout_seconds: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if isinstance(api_key, SecretStr):
            api_key = api_key.get_secret_value()
        self._api_key = api_key or ""
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[StructuredModel],
        context: Mapping[str, Any] | None = None,
    ) -> StructuredModel:
        del context
        if not self._api_key:
            raise ProviderNotConfiguredError("尚未配置 DeepSeek API Key，请在后端环境变量中设置。")

        schema = json.dumps(
            response_model.model_json_schema(),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        payload = {
            "model": self._model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        f"{system_prompt}\n"
                        "只返回一个 JSON 对象，不要使用 Markdown 代码块。"
                        f"必须满足以下 JSON Schema：{schema}"
                    ),
                },
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.2,
            "stream": False,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(
                timeout=self._timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.post(
                    f"{self._base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError("DeepSeek 请求超时，请稍后重试。") from exc
        except httpx.HTTPError as exc:
            raise ProviderConnectionError("无法连接 DeepSeek 服务，请稍后重试。") from exc

        if response.status_code in {401, 403}:
            raise ProviderAuthenticationError("DeepSeek 鉴权失败，请检查后端模型配置。")
        if response.status_code == 402:
            raise ProviderInsufficientBalanceError("DeepSeek 账户余额不足，请检查账户后重试。")
        if response.status_code == 429:
            raise ProviderRateLimitError("DeepSeek 请求过于频繁，请稍后重试。")
        if response.status_code >= 400:
            raise ProviderRequestError(response.status_code)

        try:
            body = response.json()
            content = body["choices"][0]["message"]["content"]
            if not isinstance(content, str):
                raise TypeError("Model content is not a string.")
            parsed = json.loads(content)
            return response_model.model_validate(parsed)
        except (
            json.JSONDecodeError,
            KeyError,
            IndexError,
            TypeError,
            ValidationError,
        ) as exc:
            raise LLMResponseValidationError("模型响应不是符合预期结构的 JSON。") from exc
