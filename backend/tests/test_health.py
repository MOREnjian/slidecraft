from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import inspect

from slidecraft_backend.domain.enums import TaskStatus
from slidecraft_backend.domain.schemas import PresentationRequest
from slidecraft_backend.main import app, create_app
from slidecraft_backend.persistence.database import Database
from slidecraft_backend.services.task_service import TaskService

client = TestClient(app)


def test_health_returns_service_metadata() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "SlideCraft API",
        "version": "0.1.0",
        "environment": "development",
    }


def test_root_points_to_api_documentation() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["docs"] == "/docs"


def test_cors_allows_local_frontend_origin() -> None:
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_application_startup_creates_database_schema(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database = Database(f"sqlite:///{tmp_path / 'startup-test.db'}")
    monkeypatch.setattr(
        "slidecraft_backend.main.get_database",
        lambda: database,
    )

    with TestClient(create_app()) as client:
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        assert set(inspect(database.engine).get_table_names()) == {
            "file_artifacts",
            "generation_tasks",
            "presentations",
            "slides",
        }

    database.dispose()


def test_application_startup_marks_running_tasks_interrupted(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database = Database(f"sqlite:///{tmp_path / 'startup-recovery.db'}")
    database.create_schema()
    service = TaskService(database)
    task = service.create_task(
        PresentationRequest(
            topic="重启恢复",
            audience="开发者",
            purpose="验证应用启动恢复",
            slide_count=3,
        )
    )
    service.transition_task(task.id, TaskStatus.ANALYZING)
    monkeypatch.setattr(
        "slidecraft_backend.main.get_database",
        lambda: database,
    )

    with TestClient(create_app()):
        recovered = service.get_task(task.id)

    assert recovered.status is TaskStatus.INTERRUPTED
    assert recovered.finished_at is not None
    database.dispose()
