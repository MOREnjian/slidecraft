from collections import deque
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ValidationError

from slidecraft_backend.domain.enums import LayoutType
from slidecraft_backend.domain.outline import PresentationOutline
from slidecraft_backend.domain.slide_content import RegeneratedSlide, SlidePlan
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
        payload: (
            BaseModel
            | Mapping[str, Any]
            | Exception
            | list[BaseModel | Mapping[str, Any] | Exception | None]
            | tuple[BaseModel | Mapping[str, Any] | Exception | None, ...]
            | None
        ) = None,
    ) -> None:
        queued = payload if isinstance(payload, (list, tuple)) else [payload]
        self._payloads = deque(queued)
        self.calls = 0

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[StructuredModel],
        context: Mapping[str, Any] | None = None,
    ) -> StructuredModel:
        del system_prompt, user_prompt
        self.calls += 1
        if not self._payloads:
            raise ProviderNotConfiguredError("FakeProvider 的预设响应已经用完。")
        payload: Any = self._payloads.popleft()
        if isinstance(payload, ProviderError):
            raise payload

        if payload is None:
            context = context or {}
            if response_model is PresentationOutline:
                payload = self._sample_outline(context)
            elif response_model is SlidePlan:
                payload = self._sample_slide_plan(context)
            elif response_model is RegeneratedSlide:
                payload = self._sample_regenerated_slide(context or {})
            else:
                raise ProviderNotConfiguredError("FakeProvider 没有为当前响应模型配置离线数据。")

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

    @staticmethod
    def _sample_slide_plan(context: Mapping[str, Any]) -> dict[str, Any]:
        outline = PresentationOutline.model_validate(context["outline"])
        planned_slides: list[dict[str, Any]] = []
        for outline_slide in outline.slides:
            points = outline_slide.key_points
            base = {
                "slide_index": outline_slide.slide_index,
                "title": outline_slide.title,
                "layout_type": outline_slide.layout_type.value,
            }
            if outline_slide.layout_type is LayoutType.TITLE:
                base["subtitle"] = outline_slide.key_message
            elif outline_slide.layout_type is LayoutType.BULLET_LIST:
                base["bullets"] = points
            elif outline_slide.layout_type is LayoutType.TWO_COLUMN:
                midpoint = max(1, len(points) // 2)
                base["left_column"] = points[:midpoint]
                base["right_column"] = points[midpoint:] or points[:1]
            elif outline_slide.layout_type is LayoutType.IMAGE_TEXT:
                base["image_placeholder_description"] = outline_slide.key_message
                base["bullets"] = points
            elif outline_slide.layout_type is LayoutType.CHART:
                base["chart_title"] = outline_slide.key_message
                base["chart_categories"] = ["阶段一", "阶段二"]
                base["chart_series"] = [{"name": "示例数值", "values": [1.0, 2.0]}]
            planned_slides.append(base)
        return {"slides": planned_slides}

    @staticmethod
    def _sample_regenerated_slide(context: Mapping[str, Any]) -> dict[str, Any]:
        target = context.get("target_outline")
        if not isinstance(target, Mapping):
            target = {}
        layout_value = target.get("layout_type") or LayoutType.TITLE.value
        layout = LayoutType(str(layout_value))
        slide_index = int(target.get("slide_index") or 0)
        title = str(target.get("title") or "重新生成的页面")
        key_message = str(target.get("key_message") or target.get("title") or "离线重生成要点")
        slide: dict[str, Any] = {
            "slide_index": slide_index,
            "title": title,
            "layout_type": layout.value,
            "speaker_notes": "基于已确认大纲重新生成的离线示例。",
        }
        if layout is LayoutType.TITLE:
            slide["subtitle"] = f"重新生成版本：{key_message}"[:180]
        elif layout is LayoutType.BULLET_LIST:
            slide["bullets"] = [
                f"重新生成的要点：{key_message}"[:180],
                "已在保留页面结构的前提下刷新本页内容。",
            ]
        elif layout is LayoutType.TWO_COLUMN:
            slide["left_column"] = [f"重新生成的左栏要点：{key_message}"[:100]]
            slide["right_column"] = ["已根据已确认大纲重新组织右栏内容。"]
        elif layout is LayoutType.IMAGE_TEXT:
            slide["image_placeholder_description"] = f"重新生成的视觉占位：{key_message}"[:120]
            slide["bullets"] = [f"重新生成的要点：{key_message}"[:150]]
        elif layout is LayoutType.CHART:
            slide["chart_title"] = f"重新生成图表：{key_message}"[:80]
            slide["chart_categories"] = ["阶段一", "阶段二"]
            slide["chart_series"] = [{"name": "重新生成数值", "values": [2.0, 3.0]}]
        return {"slide": slide}
