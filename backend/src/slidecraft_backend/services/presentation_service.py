from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import select

from slidecraft_backend.domain.enums import (
    PresentationStatus,
    ValidationStatus,
)
from slidecraft_backend.domain.errors import ApplicationError
from slidecraft_backend.domain.outline import PresentationOutline
from slidecraft_backend.domain.schemas import PresentationData, SlideData
from slidecraft_backend.domain.slide_content import SlidePlan
from slidecraft_backend.persistence.database import Database, utc_now
from slidecraft_backend.persistence.orm import PresentationRecord, SlideRecord


class PresentationNotFoundError(ApplicationError):
    code = "PRESENTATION_NOT_FOUND"
    http_status = 404

    def __init__(self, presentation_id: UUID) -> None:
        self.presentation_id = presentation_id
        super().__init__(f"演示文稿 {presentation_id} 不存在。")


class PresentationPlanInvalidError(ApplicationError):
    code = "PRESENTATION_PLAN_INVALID"
    http_status = 409

    def __init__(self, presentation_id: UUID) -> None:
        self.presentation_id = presentation_id
        super().__init__(f"演示文稿 {presentation_id} 的已存储页面无法组成有效页面计划。")


class PresentationService:
    def __init__(self, database: Database) -> None:
        self.database = database

    def save_plan(
        self,
        *,
        task_id: UUID,
        outline: PresentationOutline,
        plan: SlidePlan,
        theme: str,
    ) -> PresentationData:
        now = utc_now()
        presentation_id = uuid4()
        record = PresentationRecord(
            id=str(presentation_id),
            task_id=str(task_id),
            title=outline.title,
            audience=outline.audience,
            purpose=outline.purpose,
            theme=theme,
            slide_count=len(plan.slides),
            status=PresentationStatus.DRAFT.value,
            created_at=now,
            updated_at=now,
            slides=[
                SlideRecord(
                    id=str(uuid4()),
                    slide_index=slide.slide_index,
                    layout_type=slide.layout_type.value,
                    title=slide.title,
                    content=slide.model_dump(mode="json"),
                    validation_status=ValidationStatus.PASSED.value,
                    validation_messages=[],
                    updated_at=now,
                )
                for slide in plan.slides
            ],
        )
        with self.database.transaction() as session:
            session.add(record)
            session.flush()
            return self._to_data(record)

    def mark_ready(self, presentation_id: UUID) -> PresentationData:
        with self.database.transaction() as session:
            record = session.get(PresentationRecord, str(presentation_id))
            if record is None:
                raise PresentationNotFoundError(presentation_id)
            record.status = PresentationStatus.READY.value
            record.updated_at = utc_now()
            session.flush()
            return self._to_data(record)

    def get_presentation(self, presentation_id: UUID) -> PresentationData:
        with self.database.session() as session:
            record = session.get(PresentationRecord, str(presentation_id))
            if record is None:
                raise PresentationNotFoundError(presentation_id)
            return self._to_data(record)

    def get_for_task(self, task_id: UUID) -> PresentationData | None:
        with self.database.session() as session:
            record = session.scalar(
                select(PresentationRecord).where(PresentationRecord.task_id == str(task_id))
            )
            return self._to_data(record) if record is not None else None

    def get_slides(self, presentation_id: UUID) -> list[SlideData]:
        with self.database.session() as session:
            presentation = session.get(PresentationRecord, str(presentation_id))
            if presentation is None:
                raise PresentationNotFoundError(presentation_id)
            records = session.scalars(
                select(SlideRecord)
                .where(SlideRecord.presentation_id == str(presentation_id))
                .order_by(SlideRecord.slide_index)
            ).all()
            return [self._slide_to_data(record) for record in records]

    def get_plan(self, presentation_id: UUID) -> SlidePlan:
        """Derive a validated SlidePlan from the currently persisted slide rows."""
        with self.database.session() as session:
            presentation = session.get(PresentationRecord, str(presentation_id))
            if presentation is None:
                raise PresentationNotFoundError(presentation_id)
            records = session.scalars(
                select(SlideRecord)
                .where(SlideRecord.presentation_id == str(presentation_id))
                .order_by(SlideRecord.slide_index)
            ).all()
            try:
                plan = SlidePlan.model_validate({"slides": [record.content for record in records]})
            except ValidationError as exc:
                raise PresentationPlanInvalidError(presentation_id) from exc
            if len(plan.slides) != presentation.slide_count:
                raise PresentationPlanInvalidError(presentation_id)
            return plan

    @staticmethod
    def _to_data(record: PresentationRecord) -> PresentationData:
        return PresentationData(
            id=UUID(record.id),
            task_id=UUID(record.task_id),
            title=record.title,
            audience=record.audience,
            purpose=record.purpose,
            theme=record.theme,
            slide_count=record.slide_count,
            status=PresentationStatus(record.status),
            created_at=record.created_at,
            updated_at=record.updated_at,
        )

    @staticmethod
    def _slide_to_data(record: SlideRecord) -> SlideData:
        return SlideData(
            id=UUID(record.id),
            presentation_id=UUID(record.presentation_id),
            slide_index=record.slide_index,
            layout_type=record.layout_type,
            title=record.title,
            content=record.content,
            validation_status=ValidationStatus(record.validation_status),
            validation_messages=record.validation_messages,
            updated_at=record.updated_at,
        )
