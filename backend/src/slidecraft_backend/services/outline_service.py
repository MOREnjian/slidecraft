import json

from slidecraft_backend.domain.errors import ApplicationError
from slidecraft_backend.domain.outline import PresentationOutline
from slidecraft_backend.domain.schemas import PresentationRequest
from slidecraft_backend.providers.base import LLMProvider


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

    async def generate(self, request: PresentationRequest) -> PresentationOutline:
        outline = await self.provider.generate_structured(
            system_prompt=self.system_prompt,
            user_prompt=json.dumps(
                request.model_dump(mode="json"),
                ensure_ascii=False,
            ),
            response_model=PresentationOutline,
            context=request.model_dump(mode="json"),
        )
        if len(outline.slides) != request.slide_count:
            raise OutlineValidationError(
                "大纲页数与请求不一致。",
                details={
                    "expected": request.slide_count,
                    "actual": len(outline.slides),
                },
            )

        return outline.model_copy(
            update={
                "audience": request.audience,
                "purpose": request.purpose,
            }
        )
