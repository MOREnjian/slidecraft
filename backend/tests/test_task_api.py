from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pptx import Presentation as PptxPresentation

from slidecraft_backend.api.dependencies import get_llm_provider
from slidecraft_backend.config import Settings, get_settings
from slidecraft_backend.domain.enums import TaskStatus
from slidecraft_backend.domain.schemas import PresentationRequest
from slidecraft_backend.main import app, create_app
from slidecraft_backend.persistence.database import Database, get_database
from slidecraft_backend.persistence.orm import FileArtifactRecord
from slidecraft_backend.providers.base import ProviderRequestError
from slidecraft_backend.providers.fake import FakeProvider
from slidecraft_backend.services.artifact_service import (
    PPTX_MEDIA_TYPE,
    safe_presentation_filename,
)
from slidecraft_backend.services.task_service import TaskService

client = TestClient(app)


@pytest.fixture
def task_environment(
    tmp_path: Path,
) -> Iterator[tuple[Database, Path]]:
    database = Database(f"sqlite:///{tmp_path / 'tasks.db'}")
    database.create_schema()
    storage = tmp_path / "storage"
    settings = Settings(
        llm_provider="fake",
        database_url=database.database_url,
        artifact_storage_dir=str(storage),
    )
    app.dependency_overrides[get_database] = lambda: database
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        yield database, storage
    finally:
        app.dependency_overrides.clear()
        database.dispose()


def request_body(slide_count: int = 5) -> dict[str, object]:
    return {
        "topic": "FastAPI 任务闭环",
        "audience": "项目评审者",
        "purpose": "验证离线任务生成与下载",
        "slide_count": slide_count,
        "style": "简洁技术风",
    }


def test_full_task_flow_with_fake_provider_downloads_editable_pptx(
    task_environment: tuple[Database, Path],
) -> None:
    database, storage = task_environment

    created = client.post("/api/v1/tasks", json=request_body())
    assert created.status_code == 202
    assert created.json()["status"] == "QUEUED"
    task_id = created.json()["id"]

    waiting = client.get(f"/api/v1/tasks/{task_id}")
    assert waiting.status_code == 200
    waiting_body = waiting.json()
    assert waiting_body["status"] == "AWAITING_OUTLINE_CONFIRMATION"
    assert len(waiting_body["outline"]["slides"]) == 5
    assert waiting_body["presentation_id"] is None
    assert waiting_body["artifact_id"] is None

    outline = waiting_body["outline"]
    outline["slides"][0]["title"] = "用户确认后的主标题"
    outline["audience"] = "不应覆盖原始请求"
    confirmed = client.post(
        f"/api/v1/tasks/{task_id}/confirm-outline",
        json=outline,
    )
    assert confirmed.status_code == 202
    assert confirmed.json()["status"] == "GENERATING"

    detail = client.get(f"/api/v1/tasks/{task_id}")
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["status"] == "COMPLETED"
    assert detail_body["error_message"] is None
    assert detail_body["outline"]["audience"] == "项目评审者"
    assert detail_body["outline"]["slides"][0]["title"] == "用户确认后的主标题"
    assert detail_body["presentation_id"] is not None
    assert detail_body["artifact_id"] is not None

    presentation_id = detail_body["presentation_id"]
    artifact_id = detail_body["artifact_id"]
    presentation = client.get(f"/api/v1/presentations/{presentation_id}")
    assert presentation.status_code == 200
    presentation_body = presentation.json()
    assert presentation_body["task_id"] == task_id
    assert presentation_body["status"] == "READY"
    assert presentation_body["slide_count"] == 5
    assert presentation_body["theme"] == "简洁技术风"
    assert presentation_body["audience"] == "项目评审者"

    slides = client.get(f"/api/v1/presentations/{presentation_id}/slides")
    assert slides.status_code == 200
    slide_items = slides.json()
    assert [slide["slide_index"] for slide in slide_items] == [0, 1, 2, 3, 4]
    assert [slide["layout_type"] for slide in slide_items] == [
        "TITLE",
        "BULLET_LIST",
        "TWO_COLUMN",
        "IMAGE_TEXT",
        "CHART",
    ]
    assert slide_items[0]["title"] == "用户确认后的主标题"
    assert all(slide["validation_status"] == "PASSED" for slide in slide_items)
    assert slide_items[4]["content"]["layout_type"] == "CHART"

    tasks = client.get("/api/v1/tasks")
    assert tasks.status_code == 200
    tasks_body = tasks.json()
    assert tasks_body["total"] == 1
    assert tasks_body["items"][0]["id"] == task_id
    assert tasks_body["items"][0]["artifact_id"] == artifact_id

    download = client.get(f"/api/v1/artifacts/{artifact_id}/download")
    assert download.status_code == 200
    assert download.headers["content-type"] == PPTX_MEDIA_TYPE
    disposition = download.headers["content-disposition"]
    assert disposition.startswith("attachment;")
    assert disposition.endswith(".pptx")
    assert download.content.startswith(b"PK")
    rendered = PptxPresentation(BytesIO(download.content))
    assert len(rendered.slides) == 5

    stored_files = list(storage.iterdir())
    assert len(stored_files) == 1
    assert stored_files[0].resolve().is_relative_to(storage.resolve())
    assert stored_files[0].stat().st_size == len(download.content)

    # A compromised database path must never escape the controlled directory.
    outside = storage.parent / "outside.pptx"
    outside.write_bytes(download.content)
    with database.transaction() as session:
        artifact = session.get(FileArtifactRecord, artifact_id)
        assert artifact is not None
        artifact.file_path = str(outside)
    blocked = client.get(f"/api/v1/artifacts/{artifact_id}/download")
    assert blocked.status_code == 404
    assert blocked.json()["error"]["code"] == "ARTIFACT_NOT_FOUND"


def test_outline_generation_failure_is_persisted(
    task_environment: tuple[Database, Path],
) -> None:
    app.dependency_overrides[get_llm_provider] = lambda: FakeProvider(
        payload=ProviderRequestError(429)
    )

    created = client.post("/api/v1/tasks", json=request_body(slide_count=3))
    assert created.status_code == 202

    detail = client.get(f"/api/v1/tasks/{created.json()['id']}").json()
    assert detail["status"] == "FAILED"
    assert detail["error_message"] == "模型服务返回 HTTP 429。"
    assert detail["outline"] is None
    assert detail["presentation_id"] is None
    assert detail["artifact_id"] is None


def test_page_planning_failure_leaves_no_presentation_or_artifact(
    task_environment: tuple[Database, Path],
) -> None:
    provider = FakeProvider(payload=[None, ProviderRequestError(503)])
    app.dependency_overrides[get_llm_provider] = lambda: provider

    created = client.post("/api/v1/tasks", json=request_body(slide_count=3))
    task_id = created.json()["id"]
    outline = client.get(f"/api/v1/tasks/{task_id}").json()["outline"]
    confirmed = client.post(
        f"/api/v1/tasks/{task_id}/confirm-outline",
        json=outline,
    )
    assert confirmed.status_code == 202

    detail = client.get(f"/api/v1/tasks/{task_id}").json()
    assert detail["status"] == "FAILED"
    assert detail["error_message"] == "模型服务返回 HTTP 503。"
    assert detail["presentation_id"] is None
    assert detail["artifact_id"] is None
    assert provider.calls == 2


def test_confirm_rejects_slide_count_mismatch_without_changing_state(
    task_environment: tuple[Database, Path],
) -> None:
    created = client.post("/api/v1/tasks", json=request_body(slide_count=3))
    task_id = created.json()["id"]
    outline = client.get(f"/api/v1/tasks/{task_id}").json()["outline"]
    outline["slides"] = outline["slides"][:2]

    response = client.post(
        f"/api/v1/tasks/{task_id}/confirm-outline",
        json=outline,
    )

    assert response.status_code == 422
    assert response.json()["error"] == {
        "code": "OUTLINE_SLIDE_COUNT_MISMATCH",
        "message": "确认大纲的页数与任务请求不一致。",
        "details": {"expected": 3, "actual": 2},
    }
    detail = client.get(f"/api/v1/tasks/{task_id}").json()
    assert detail["status"] == "AWAITING_OUTLINE_CONFIRMATION"


def test_repeated_confirmation_returns_conflict_without_duplicate_execution(
    task_environment: tuple[Database, Path],
) -> None:
    created = client.post("/api/v1/tasks", json=request_body(slide_count=3))
    task_id = created.json()["id"]
    outline = client.get(f"/api/v1/tasks/{task_id}").json()["outline"]
    first = client.post(
        f"/api/v1/tasks/{task_id}/confirm-outline",
        json=outline,
    )
    assert first.status_code == 202

    second = client.post(
        f"/api/v1/tasks/{task_id}/confirm-outline",
        json=outline,
    )

    assert second.status_code == 409
    assert second.json()["error"]["code"] == "TASK_STATE_CONFLICT"
    assert second.json()["error"]["details"] == {
        "current": "COMPLETED",
        "requested": "GENERATING",
    }
    detail = client.get(f"/api/v1/tasks/{task_id}").json()
    assert detail["status"] == "COMPLETED"
    assert len(client.get(f"/api/v1/presentations/{detail['presentation_id']}/slides").json()) == 3


def test_missing_resources_return_stable_not_found_errors(
    task_environment: tuple[Database, Path],
) -> None:
    missing = uuid4()

    task = client.get(f"/api/v1/tasks/{missing}")
    presentation = client.get(f"/api/v1/presentations/{missing}")
    slides = client.get(f"/api/v1/presentations/{missing}/slides")
    artifact = client.get(f"/api/v1/artifacts/{missing}/download")

    assert task.status_code == presentation.status_code == 404
    assert slides.status_code == artifact.status_code == 404
    assert task.json()["error"]["code"] == "TASK_NOT_FOUND"
    assert presentation.json()["error"]["code"] == "PRESENTATION_NOT_FOUND"
    assert slides.json()["error"]["code"] == "PRESENTATION_NOT_FOUND"
    assert artifact.json()["error"]["code"] == "ARTIFACT_NOT_FOUND"


def test_startup_marks_persisted_running_tasks_interrupted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = Database(f"sqlite:///{tmp_path / 'interrupted.db'}")
    database.create_schema()
    service = TaskService(database)
    task = service.create_task(
        PresentationRequest(
            topic="服务重启测试",
            audience="开发者",
            purpose="验证中断恢复",
            slide_count=2,
        )
    )
    service.transition_task(task.id, TaskStatus.ANALYZING)
    monkeypatch.setattr("slidecraft_backend.main.get_database", lambda: database)

    with TestClient(create_app()) as startup_client:
        health = startup_client.get("/api/v1/health")
        assert health.status_code == 200

    interrupted = service.get_task(task.id)
    assert interrupted.status is TaskStatus.INTERRUPTED
    assert interrupted.finished_at is not None
    database.dispose()


def test_artifact_filename_is_safe_for_windows_downloads() -> None:
    assert safe_presentation_filename("../CON") == "presentation-CON.pptx"
    assert safe_presentation_filename("CON") == "presentation-CON.pptx"
    assert safe_presentation_filename("季度/汇报:*?") == "季度_汇报.pptx"
