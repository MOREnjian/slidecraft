from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import case, func, select, update

from slidecraft_backend.domain.enums import (
    RUNNING_TASK_STATUSES,
    TERMINAL_TASK_STATUSES,
    InvalidTaskStateTransition,
    TaskStatus,
    ensure_transition,
)
from slidecraft_backend.domain.errors import ApplicationError
from slidecraft_backend.domain.outline import PresentationOutline
from slidecraft_backend.domain.schemas import (
    GenerationTaskData,
    PresentationRequest,
)
from slidecraft_backend.persistence.database import Database, utc_now
from slidecraft_backend.persistence.orm import GenerationTaskRecord


class TaskNotFoundError(ApplicationError):
    code = "TASK_NOT_FOUND"
    http_status = 404

    def __init__(self, task_id: UUID) -> None:
        self.task_id = task_id
        super().__init__(f"生成任务 {task_id} 不存在。")


class OutlineSlideCountMismatchError(ApplicationError):
    code = "OUTLINE_SLIDE_COUNT_MISMATCH"
    http_status = 422

    def __init__(self, expected: int, actual: int) -> None:
        super().__init__(
            "确认大纲的页数与任务请求不一致。",
            details={"expected": expected, "actual": actual},
        )


class TaskService:
    def __init__(self, database: Database) -> None:
        self.database = database

    def create_task(self, request: PresentationRequest) -> GenerationTaskData:
        now = utc_now()
        record = GenerationTaskRecord(
            id=str(uuid4()),
            status=TaskStatus.QUEUED.value,
            input=request.model_dump(mode="json"),
            outline=None,
            error_message=None,
            created_at=now,
            updated_at=now,
            started_at=None,
            finished_at=None,
        )
        with self.database.transaction() as session:
            session.add(record)
            session.flush()
            return self._to_data(record)

    def list_tasks(
        self,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[GenerationTaskData], int]:
        with self.database.session() as session:
            total = session.scalar(select(func.count()).select_from(GenerationTaskRecord)) or 0
            records = session.scalars(
                select(GenerationTaskRecord)
                .order_by(
                    GenerationTaskRecord.created_at.desc(),
                    GenerationTaskRecord.id.desc(),
                )
                .offset(offset)
                .limit(limit)
            ).all()
            return [self._to_data(record) for record in records], total

    def get_task(self, task_id: UUID) -> GenerationTaskData:
        with self.database.session() as session:
            record = session.get(GenerationTaskRecord, str(task_id))
            if record is None:
                raise TaskNotFoundError(task_id)
            return self._to_data(record)

    def save_outline(
        self,
        task_id: UUID,
        outline: PresentationOutline,
    ) -> PresentationOutline:
        with self.database.transaction() as session:
            record = session.get(GenerationTaskRecord, str(task_id))
            if record is None:
                raise TaskNotFoundError(task_id)
            if TaskStatus(record.status) is not TaskStatus.ANALYZING:
                raise ValueError("An outline can only be stored while analyzing.")
            record.outline = outline.model_dump(mode="json")
            record.updated_at = utc_now()
            session.flush()
            return outline

    def get_outline(self, task_id: UUID) -> PresentationOutline | None:
        with self.database.session() as session:
            record = session.get(GenerationTaskRecord, str(task_id))
            if record is None:
                raise TaskNotFoundError(task_id)
            if record.outline is None:
                return None
            return PresentationOutline.model_validate(record.outline)

    def claim_outline_confirmation(
        self,
        task_id: UUID,
        outline: PresentationOutline,
    ) -> tuple[GenerationTaskData, PresentationOutline]:
        """Atomically move a task to GENERATING and store its confirmed outline."""
        with self.database.transaction() as session:
            record = session.get(GenerationTaskRecord, str(task_id))
            if record is None:
                raise TaskNotFoundError(task_id)

            current = TaskStatus(record.status)
            target = TaskStatus.GENERATING
            ensure_transition(current, target)
            request = PresentationRequest.model_validate(record.input)
            if len(outline.slides) != request.slide_count:
                raise OutlineSlideCountMismatchError(
                    expected=request.slide_count,
                    actual=len(outline.slides),
                )

            confirmed = outline.model_copy(
                update={
                    "audience": request.audience,
                    "purpose": request.purpose,
                }
            )
            now = utc_now()
            result = session.execute(
                update(GenerationTaskRecord)
                .where(
                    GenerationTaskRecord.id == str(task_id),
                    GenerationTaskRecord.status == current.value,
                )
                .values(
                    status=target.value,
                    outline=confirmed.model_dump(mode="json"),
                    updated_at=now,
                )
                .execution_options(synchronize_session=False)
            )
            if result.rowcount != 1:
                session.expire(record)
                raise InvalidTaskStateTransition(TaskStatus(record.status), target)

            record.status = target.value
            record.outline = confirmed.model_dump(mode="json")
            record.updated_at = now
            return self._to_data(record), confirmed

    def transition_task(
        self,
        task_id: UUID,
        target: TaskStatus,
        *,
        error_message: str | None = None,
    ) -> GenerationTaskData:
        with self.database.transaction() as session:
            record = session.get(GenerationTaskRecord, str(task_id))
            if record is None:
                raise TaskNotFoundError(task_id)

            current = TaskStatus(record.status)
            ensure_transition(current, target)
            if error_message is not None and target is not TaskStatus.FAILED:
                raise ValueError("error_message can only be set for FAILED tasks.")

            now = utc_now()
            values: dict[str, object] = {
                "status": target.value,
                "updated_at": now,
            }
            if target is TaskStatus.ANALYZING:
                values["started_at"] = case(
                    (
                        GenerationTaskRecord.started_at.is_(None),
                        now,
                    ),
                    else_=GenerationTaskRecord.started_at,
                )
            if target in TERMINAL_TASK_STATUSES:
                values["finished_at"] = now
            if target is TaskStatus.FAILED:
                values["error_message"] = error_message or "Task failed."

            result = session.execute(
                update(GenerationTaskRecord)
                .where(
                    GenerationTaskRecord.id == str(task_id),
                    GenerationTaskRecord.status == current.value,
                )
                .values(**values)
                .execution_options(synchronize_session=False)
            )
            if result.rowcount != 1:
                session.expire(record)
                refreshed = session.get(GenerationTaskRecord, str(task_id))
                actual = TaskStatus(refreshed.status) if refreshed is not None else current
                raise InvalidTaskStateTransition(actual, target)

            session.expire(record)
            refreshed = session.get(GenerationTaskRecord, str(task_id))
            if refreshed is None:
                raise TaskNotFoundError(task_id)
            return self._to_data(refreshed)

    def mark_running_tasks_interrupted(self) -> list[GenerationTaskData]:
        with self.database.transaction() as session:
            records = session.scalars(
                select(GenerationTaskRecord).where(
                    GenerationTaskRecord.status.in_(
                        [status.value for status in RUNNING_TASK_STATUSES]
                    )
                )
            ).all()

            now: datetime = utc_now()
            interrupted: list[GenerationTaskData] = []
            for record in records:
                current = TaskStatus(record.status)
                ensure_transition(current, TaskStatus.INTERRUPTED)
                record.status = TaskStatus.INTERRUPTED.value
                record.updated_at = now
                record.finished_at = now
                session.flush()
                interrupted.append(self._to_data(record))
            return interrupted

    @staticmethod
    def _to_data(record: GenerationTaskRecord) -> GenerationTaskData:
        return GenerationTaskData(
            id=UUID(record.id),
            status=TaskStatus(record.status),
            input=PresentationRequest.model_validate(record.input),
            error_message=record.error_message,
            created_at=record.created_at,
            updated_at=record.updated_at,
            started_at=record.started_at,
            finished_at=record.finished_at,
        )
