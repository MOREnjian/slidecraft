from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ValidationError

from slidecraft_backend.domain.enums import LayoutType
from slidecraft_backend.domain.outline import PresentationOutline
from slidecraft_backend.providers.base import (
    LLMResponseValidationError,
    ProviderError,
    ProviderNotConfiguredError,
    StructuredModel,
)


class FakeProvider:
    """Offline provider for deterministic tests and mock demonstrations."""

    def __init__(
        self,
        payload: BaseModel | Mapping[str, Any] | Exception | None = None,
    ) -> None:
        self._payload = payload

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[StructuredModel],
        context: Mapping[str, Any] | None = None,
    ) -> StructuredModel:
        del system_prompt, user_prompt
        payload: Any = self._payload
        if isinstance(payload, ProviderError):
            raise payload

        if payload is None:
            if response_model is not PresentationOutline:
                raise ProviderNotConfiguredError("FakeProvider 没有为当前响应模型配置离线数据。")
            payload = self._sample_outline(context or {})

        try:
            return response_model.model_validate(payload)
        except ValidationError as exc:
            raise LLMResponseValidationError("离线 Provider 返回了不符合 Schema 的数据。") from exc

    @staticmethod
    def _sample_outline(context: Mapping[str, Any]) -> dict[str, Any]:
        topic = str(context.get("topic") or "SlideCraft 示例主题")
        audience = str(context.get("audience") or "项目评审者")
        purpose = str(context.get("purpose") or "验证离线生成流程")
        slide_count = int(context.get("slide_count") or 5)
        layouts = [
            LayoutType.TITLE,
            LayoutType.BULLET_LIST,
            LayoutType.TWO_COLUMN,
            LayoutType.IMAGE_TEXT,
            LayoutType.CHART,
            LayoutType.BULLET_LIST,
            LayoutType.TWO_COLUMN,
            LayoutType.BULLET_LIST,
            LayoutType.TWO_COLUMN,
            LayoutType.BULLET_LIST,
        ]
        slides: list[dict[str, Any]] = []
        for index in range(slide_count):
            layout = layouts[index % len(layouts)] if index else LayoutType.TITLE
            slides.append(
                {
                    "slide_index": index,
                    "title": topic if index == 0 else f"{topic} · 第 {index + 1} 部分",
                    "key_message": (f"围绕“{purpose}”组织第 {index + 1} 页的核心信息"),
                    "layout_type": layout.value,
                    "key_points": [
                        f"面向{audience}的关键要点",
                        "离线示例数据，不代表真实模型生成质量",
                    ],
                }
            )

        return {
            "title": topic,
            "audience": audience,
            "purpose": purpose,
            "narrative": "问题引入、核心内容拆解、证据说明与结论回顾。",
            "slides": slides,
        }
