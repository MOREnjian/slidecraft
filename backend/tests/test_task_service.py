from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest

from slidecraft_backend.domain.enums import (
    InvalidTaskStateTransition,
    TaskStatus,
)
from slidecraft_backend.domain.schemas import PresentationRequest
from slidecraft_backend.persistence.database import Database
from slidecraft_backend.services.task_service import TaskNotFoundError, TaskService


@pytest.fixture
def database(tmp_path: Path) -> Iterator[Database]:
    database = Database(f"sqlite:///{tmp_path / 'slidecraft-test.db'}")
    database.create_schema()
    yield database
    database.dispose()


@pytest.fixture
def service(database: Database) -> TaskService:
    return TaskService(database)


@pytest.fixture
def request_data() -> PresentationRequest:
    return PresentationRequest(
        topic="Python 后端工程实践",
        audience="计算机专业学生",
        purpose="介绍 FastAPI 与持久化基础",
        slide_count=8,
        style="简洁技术风",
    )


def test_create_and_read_task_persists_across_database_instances(
    database: Database,
    service: TaskService,
    request_data: PresentationRequest,
) -> None:
    created = service.create_task(request_data)

    assert created.status is TaskStatus.QUEUED
    assert created.input == request_data
    assert created.started_at is None
    assert created.finished_at is None
    assert created.created_at == created.updated_at

    database.dispose()
    reopened = Database(database.database_url)
    try:
        loaded = TaskService(reopened).get_task(created.id)
    finally:
        reopened.dispose()

    assert loaded == created


def test_transition_records_start_and_finish_times(
    service: TaskService,
    request_data: PresentationRequest,
) -> None:
    task = service.create_task(request_data)

    analyzing = service.transition_task(task.id, TaskStatus.ANALYZING)
    assert analyzing.status is TaskStatus.ANALYZING
    assert analyzing.started_at is not None
    assert analyzing.finished_at is None

    waiting = service.transition_task(
        task.id,
        TaskStatus.AWAITING_OUTLINE_CONFIRMATION,
    )
    generating = service.transition_task(waiting.id, TaskStatus.GENERATING)
    validating = service.transition_task(generating.id, TaskStatus.VALIDATING)
    exporting = service.transition_task(validating.id, TaskStatus.EXPORTING)
    completed = service.transition_task(exporting.id, TaskStatus.COMPLETED)

    assert completed.status is TaskStatus.COMPLETED
    assert completed.started_at is not None
    assert completed.finished_at is not None
    assert completed.error_message is None


def test_illegal_transition_does_not_change_persisted_task(
    service: TaskService,
    request_data: PresentationRequest,
) -> None:
    task = service.create_task(request_data)

    with pytest.raises(InvalidTaskStateTransition):
        service.transition_task(task.id, TaskStatus.COMPLETED)

    unchanged = service.get_task(task.id)
    assert unchanged.status is TaskStatus.QUEUED
    assert unchanged.finished_at is None


def test_failed_transition_stores_user_facing_error(
    service: TaskService,
    request_data: PresentationRequest,
) -> None:
    task = service.create_task(request_data)
    service.transition_task(task.id, TaskStatus.ANALYZING)

    failed = service.transition_task(
        task.id,
        TaskStatus.FAILED,
        error_message="模型服务暂时不可用",
    )

    assert failed.status is TaskStatus.FAILED
    assert failed.error_message == "模型服务暂时不可用"
    assert failed.finished_at is not None


def test_missing_task_raises_typed_error(service: TaskService) -> None:
    missing_id = uuid4()

    with pytest.raises(TaskNotFoundError) as exc_info:
        service.get_task(missing_id)

    assert exc_info.value.task_id == missing_id


def test_startup_marks_only_running_tasks_interrupted(
    service: TaskService,
    request_data: PresentationRequest,
) -> None:
    queued = service.create_task(request_data)
    running = service.create_task(request_data)
    waiting = service.create_task(request_data)
    service.transition_task(running.id, TaskStatus.ANALYZING)
    service.transition_task(waiting.id, TaskStatus.ANALYZING)
    service.transition_task(
        waiting.id,
        TaskStatus.AWAITING_OUTLINE_CONFIRMATION,
    )

    interrupted = service.mark_running_tasks_interrupted()

    assert [task.id for task in interrupted] == [running.id]
    assert interrupted[0].status is TaskStatus.INTERRUPTED
    assert interrupted[0].finished_at is not None
    assert service.get_task(queued.id).status is TaskStatus.QUEUED
    assert service.get_task(waiting.id).status is TaskStatus.AWAITING_OUTLINE_CONFIRMATION


def test_concurrent_transition_allows_only_one_winner(
    database: Database,
    service: TaskService,
    request_data: PresentationRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = service.create_task(request_data)
    barrier = Barrier(2)

    def synchronized_ensure(current: TaskStatus, target: TaskStatus) -> None:
        if current is TaskStatus.QUEUED and target is TaskStatus.ANALYZING:
            barrier.wait(timeout=5)
        from slidecraft_backend.domain.enums import ensure_transition

        ensure_transition(current, target)

    monkeypatch.setattr(
        "slidecraft_backend.services.task_service.ensure_transition",
        synchronized_ensure,
    )

    def attempt() -> TaskStatus | str:
        local_database = Database(database.database_url)
        try:
            try:
                result = TaskService(local_database).transition_task(
                    task.id,
                    TaskStatus.ANALYZING,
                )
                return result.status
            except InvalidTaskStateTransition:
                return "conflict"
        finally:
            local_database.dispose()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _: attempt(), range(2)))

    assert outcomes.count(TaskStatus.ANALYZING) == 1
    assert outcomes.count("conflict") == 1
    assert service.get_task(task.id).status is TaskStatus.ANALYZING
