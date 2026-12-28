import json

from slidecraft_backend.domain.errors import ApplicationError
from slidecraft_backend.domain.outline import PresentationOutline
from slidecraft_backend.domain.schemas import PresentationRequest
from slidecraft_backend.providers.base import (
    LLMProvider,
    LLMResponseValidationError,
)


class OutlineValidationError(ApplicationError):
    code = "INVALID_OUTLINE"
    http_status = 502


class OutlineService:
    system_prompt = (
        "你是一名演示文稿内容架构师。根据用户需求生成一份叙事连贯、"
        "每页信息密度适合口头讲解的大纲。"
        "slides 必须严格按 slide_index=0 开始的连续整数排列，数量等于请求页数。"
        "第一页默认使用 TITLE；后续页面根据内容从允许的 layout_type 中选择。"
        "所有可见文字使用用户的语言。"
    )

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    async def generate(
        self,
        request: PresentationRequest,
        *,
        max_repairs: int = 1,
    ) -> PresentationOutline:
        if max_repairs not in {0, 1}:
            raise ValueError("max_repairs must be 0 or 1.")
        request_json = json.dumps(request.model_dump(mode="json"), ensure_ascii=False)
        user_prompt = request_json
        errors: list[str] = []

        for attempt in range(max_repairs + 1):
            try:
                outline = await self.provider.generate_structured(
                    system_prompt=self.system_prompt,
                    user_prompt=user_prompt,
                    response_model=PresentationOutline,
                    context=request.model_dump(mode="json"),
                )
            except LLMResponseValidationError as exc:
                errors.append(exc.message)
                if attempt >= max_repairs:
                    raise
                user_prompt = (
                    f"{request_json}\n上一次输出未通过 JSON/Pydantic 校验："
                    f"{exc.message}。请返回修正后的单个 JSON 对象。"
                )
                continue

            if len(outline.slides) != request.slide_count:
                error = (
                    f"大纲页数不一致：要求 {request.slide_count} 页，实际 {len(outline.slides)} 页"
                )
                errors.append(error)
                if attempt >= max_repairs:
                    raise OutlineValidationError(
                        "大纲页数与请求不一致。",
                        details={
                            "expected": request.slide_count,
                            "actual": len(outline.slides),
                        },
                    )
                user_prompt = (
                    f"{request_json}\n上一次输出存在校验错误：{error}。"
                    "请保持同一需求与 Schema，返回修正后的单个 JSON 对象。"
                )
                continue

            return outline.model_copy(
                update={
                    "audience": request.audience,
                    "purpose": request.purpose,
                }
            )

        raise AssertionError("Outline generation loop exhausted without a result.")
