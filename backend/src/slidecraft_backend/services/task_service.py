from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import select

from slidecraft_backend.domain.enums import (
    RUNNING_TASK_STATUSES,
    TERMINAL_TASK_STATUSES,
    TaskStatus,
    ensure_transition,
)
from slidecraft_backend.domain.schemas import (
    GenerationTaskData,
    PresentationRequest,
)
from slidecraft_backend.persistence.database import Database, utc_now
from slidecraft_backend.persistence.orm import GenerationTaskRecord


class TaskNotFoundError(LookupError):
    def __init__(self, task_id: UUID) -> None:
        self.task_id = task_id
        super().__init__(f"Generation task {task_id} was not found.")


class TaskService:
    def __init__(self, database: Database) -> None:
        self.database = database

    def create_task(self, request: PresentationRequest) -> GenerationTaskData:
        now = utc_now()
        record = GenerationTaskRecord(
            id=str(uuid4()),
            status=TaskStatus.QUEUED.value,
            input=request.model_dump(mode="json"),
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

    def get_task(self, task_id: UUID) -> GenerationTaskData:
        with self.database.session() as session:
            record = session.get(GenerationTaskRecord, str(task_id))
            if record is None:
                raise TaskNotFoundError(task_id)
            return self._to_data(record)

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
            record.status = target.value
            record.updated_at = now
            if target is TaskStatus.ANALYZING:
                record.started_at = record.started_at or now
            if target in TERMINAL_TASK_STATUSES:
                record.finished_at = now
            if target is TaskStatus.FAILED:
                record.error_message = error_message or "Task failed."

            session.flush()
            return self._to_data(record)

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
