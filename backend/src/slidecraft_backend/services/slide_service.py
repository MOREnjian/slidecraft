import json
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from pydantic import ValidationError

from slidecraft_backend.domain.enums import ValidationStatus
from slidecraft_backend.domain.errors import ApplicationError
from slidecraft_backend.domain.outline import OutlineSlide, PresentationOutline
from slidecraft_backend.domain.schemas import SlideData
from slidecraft_backend.domain.slide_content import RegeneratedSlide, SlideContentBase
from slidecraft_backend.persistence.database import Database, utc_now
from slidecraft_backend.persistence.orm import (
    GenerationTaskRecord,
    PresentationRecord,
    SlideRecord,
)
from slidecraft_backend.providers.base import LLMProvider, LLMResponseValidationError
from slidecraft_backend.rendering.registry import LayoutRegistry
from slidecraft_backend.rendering.validator import LayoutValidator
from slidecraft_backend.services.presentation_service import (
    PresentationNotFoundError,
    PresentationService,
)


class SlideNotFoundError(ApplicationError):
    code = "SLIDE_NOT_FOUND"
    http_status = 404

    def __init__(self, slide_id: UUID) -> None:
        self.slide_id = slide_id
        super().__init__(f"页面 {slide_id} 不存在。")


class SlideOutlineMismatchError(ApplicationError):
    code = "SLIDE_OUTLINE_MISMATCH"
    http_status = 422

    def __init__(self, slide_id: UUID, mismatched_fields: list[str]) -> None:
        self.slide_id = slide_id
        super().__init__(
            "页面标题、布局和页码必须与已确认大纲保持一致。",
            details={"mismatched_fields": mismatched_fields},
        )


class SlideValidationError(ApplicationError):
    code = "SLIDE_VALIDATION_FAILED"
    http_status = 422

    def __init__(self, errors: list[str]) -> None:
        super().__init__(
            "页面内容未通过布局校验。",
            details={"errors": errors},
        )


class SlideConflictError(ApplicationError):
    code = "SLIDE_CONFLICT"
    http_status = 409

    def __init__(self, slide_id: UUID) -> None:
        self.slide_id = slide_id
        super().__init__("页面在操作期间已被修改，请刷新后重试。")


class ConfirmedOutlineUnavailableError(ApplicationError):
    code = "OUTLINE_NOT_CONFIRMED"
    http_status = 409

    def __init__(self, task_id: str) -> None:
        super().__init__(
            "无法读取与当前页面关联的已确认大纲。",
            details={"task_id": task_id},
        )


class SlideService:
    """Edit or regenerate one persisted slide without rewriting sibling rows."""

    regenerate_system_prompt = (
        "你是演示文稿单页重生成器。只重写指定页面，不得更改 slide_index、title 或 layout_type，"
        "不得输出其他页面。只能使用该布局 Schema 允许的字段，不输出 HTML、代码或可执行指令。"
        "内容应适合幻灯片展示，并避免把长段落塞进要点。"
    )

    def __init__(
        self,
        *,
        provider: LLMProvider,
        database: Database,
        validator: LayoutValidator | None = None,
    ) -> None:
        self.provider = provider
        self.database = database
        self.validator = validator or LayoutValidator(LayoutRegistry.default())

    def update_slide(
        self,
        slide_id: UUID,
        content: SlideContentBase | Mapping[str, Any],
    ) -> SlideData:
        canonical = self._canonical_content(content)
        with self.database.transaction() as session:
            record = session.get(SlideRecord, str(slide_id))
            if record is None:
                raise SlideNotFoundError(slide_id)
            presentation = session.get(PresentationRecord, record.presentation_id)
            if presentation is None:
                raise PresentationNotFoundError(UUID(record.presentation_id))
            task = session.get(GenerationTaskRecord, presentation.task_id)
            outline = self._confirmed_outline(task, presentation.task_id)
            expected = self._expected_outline_slide(outline, record.slide_index, slide_id)

            mismatched = self._mismatched_fields(
                canonical,
                slide_index=record.slide_index,
                record_layout=record.layout_type,
                record_title=record.title,
                expected=expected,
            )
            if mismatched:
                raise SlideOutlineMismatchError(slide_id, mismatched)
            self._ensure_valid(canonical)

            record.layout_type = canonical.layout_type.value
            record.title = canonical.title
            record.content = canonical.model_dump(mode="json")
            record.validation_status = ValidationStatus.PASSED.value
            record.validation_messages = []
            record.updated_at = self._next_timestamp(record.updated_at)
            session.flush()
            return PresentationService._slide_to_data(record)

    async def regenerate_slide(self, slide_id: UUID) -> SlideData:
        with self.database.session() as session:
            record = session.get(SlideRecord, str(slide_id))
            if record is None:
                raise SlideNotFoundError(slide_id)
            presentation = session.get(PresentationRecord, record.presentation_id)
            if presentation is None:
                raise PresentationNotFoundError(UUID(record.presentation_id))
            task = session.get(GenerationTaskRecord, presentation.task_id)
            outline = self._confirmed_outline(task, presentation.task_id)
            expected = self._expected_outline_slide(outline, record.slide_index, slide_id)
            try:
                current = self._canonical_content(
                    RegeneratedSlide.model_validate({"slide": record.content}).slide
                )
            except ValidationError as exc:
                raise SlideConflictError(slide_id) from exc

            stored_mismatches = self._mismatched_fields(
                current,
                slide_index=record.slide_index,
                record_layout=record.layout_type,
                record_title=record.title,
                expected=expected,
            )
            if stored_mismatches:
                raise SlideConflictError(slide_id)

            snapshot_updated_at = record.updated_at
            snapshot_content = dict(record.content)
            snapshot_title = record.title
            snapshot_layout = record.layout_type
            target_context = expected.model_dump(mode="json")
            current_context = current.model_dump(mode="json")
            request_context = dict(task.input) if task is not None else {}

        provider_context = {
            "request": request_context,
            "target_outline": target_context,
            "current_slide": current_context,
        }
        result = await self.provider.generate_structured(
            system_prompt=self.regenerate_system_prompt,
            user_prompt=json.dumps(
                {
                    "request": request_context,
                    "target_outline": target_context,
                    "current_slide": current_context,
                    "instruction": "仅重写 target_outline 对应页面，其余页面不在输出范围内。",
                },
                ensure_ascii=False,
            ),
            response_model=RegeneratedSlide,
            context=provider_context,
        )
        if not isinstance(result, RegeneratedSlide):
            raise LLMResponseValidationError("模型响应不是单页重生成结果。")

        regenerated = self._canonical_content(result.slide)
        mismatched = self._mismatched_fields(
            regenerated,
            slide_index=expected.slide_index,
            record_layout=snapshot_layout,
            record_title=snapshot_title,
            expected=expected,
        )
        if mismatched:
            raise SlideOutlineMismatchError(slide_id, mismatched)
        self._ensure_valid(regenerated)

        with self.database.transaction() as session:
            record = session.get(SlideRecord, str(slide_id))
            if record is None:
                raise SlideNotFoundError(slide_id)
            if (
                record.updated_at != snapshot_updated_at
                or record.content != snapshot_content
                or record.title != snapshot_title
                or record.layout_type != snapshot_layout
            ):
                raise SlideConflictError(slide_id)

            record.layout_type = regenerated.layout_type.value
            record.title = regenerated.title
            record.content = regenerated.model_dump(mode="json")
            record.validation_status = ValidationStatus.PASSED.value
            record.validation_messages = []
            record.updated_at = self._next_timestamp(record.updated_at)
            session.flush()
            return PresentationService._slide_to_data(record)

    @staticmethod
    def _canonical_content(
        content: SlideContentBase | Mapping[str, Any],
    ) -> SlideContentBase:
        data = dict(content) if isinstance(content, Mapping) else content.model_dump(mode="json")
        return RegeneratedSlide.model_validate({"slide": data}).slide

    @staticmethod
    def _confirmed_outline(
        task: GenerationTaskRecord | None,
        task_id: str,
    ) -> PresentationOutline:
        if task is None or task.outline is None:
            raise ConfirmedOutlineUnavailableError(task_id)
        try:
            return PresentationOutline.model_validate(task.outline)
        except ValidationError as exc:
            raise ConfirmedOutlineUnavailableError(task_id) from exc

    @staticmethod
    def _expected_outline_slide(
        outline: PresentationOutline,
        slide_index: int,
        slide_id: UUID,
    ) -> OutlineSlide:
        for item in outline.slides:
            if item.slide_index == slide_index:
                return item
        raise SlideOutlineMismatchError(slide_id, ["slide_index"])

    @staticmethod
    def _mismatched_fields(
        content: SlideContentBase,
        *,
        slide_index: int,
        record_layout: str,
        record_title: str,
        expected: OutlineSlide,
    ) -> list[str]:
        mismatched: list[str] = []
        if content.slide_index != slide_index or content.slide_index != expected.slide_index:
            mismatched.append("slide_index")
        if (
            content.layout_type is not expected.layout_type
            or content.layout_type.value != record_layout
        ):
            mismatched.append("layout_type")
        if content.title != expected.title or content.title != record_title:
            mismatched.append("title")
        return mismatched

    def _ensure_valid(self, content: SlideContentBase) -> None:
        errors = self.validator.validate_slide(content)
        if errors:
            raise SlideValidationError(errors)

    @staticmethod
    def _next_timestamp(previous: datetime) -> datetime:
        now = utc_now()
        if now <= previous:
            return previous + timedelta(microseconds=1)
        return now
