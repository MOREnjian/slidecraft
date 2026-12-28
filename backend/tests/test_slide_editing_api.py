import json
from collections.abc import Callable, Iterator
from copy import deepcopy
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pptx import Presentation as PptxPresentation
from sqlalchemy import select

from slidecraft_backend.api.dependencies import get_llm_provider
from slidecraft_backend.config import Settings, get_settings
from slidecraft_backend.domain.slide_content import RegeneratedSlide
from slidecraft_backend.main import app
from slidecraft_backend.persistence.database import Database, get_database
from slidecraft_backend.persistence.orm import FileArtifactRecord, SlideRecord
from slidecraft_backend.providers.fake import FakeProvider
from slidecraft_backend.services.slide_service import SlideConflictError, SlideService

client = TestClient(app)


@pytest.fixture
def editing_environment(tmp_path: Path) -> Iterator[tuple[Database, Path]]:
    database = Database(f"sqlite:///{tmp_path / 'editing.db'}")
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


def _request_body(slide_count: int = 5) -> dict[str, object]:
    return {
        "topic": "FastAPI 任务闭环",
        "audience": "项目评审者",
        "purpose": "验证页面编辑、局部重生成与重新导出",
        "slide_count": slide_count,
        "style": "简洁技术风",
    }


def _complete_presentation() -> dict[str, Any]:
    created = client.post("/api/v1/tasks", json=_request_body())
    assert created.status_code == 202
    task_id = created.json()["id"]
    outline = client.get(f"/api/v1/tasks/{task_id}").json()["outline"]
    confirmed = client.post(
        f"/api/v1/tasks/{task_id}/confirm-outline",
        json=outline,
    )
    assert confirmed.status_code == 202
    detail = client.get(f"/api/v1/tasks/{task_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["status"] == "COMPLETED"
    return body


def _slide_rows_as_canonical_bytes(database: Database) -> list[bytes]:
    """Serialize every persisted slide column so unchanged rows compare byte-for-byte."""
    with database.session() as session:
        records = session.scalars(select(SlideRecord).order_by(SlideRecord.slide_index)).all()
        rows: list[list[Any]] = []
        for record in records:
            rows.append(
                [
                    record.id,
                    record.presentation_id,
                    record.slide_index,
                    record.layout_type,
                    record.title,
                    record.content,
                    record.validation_status,
                    record.validation_messages,
                    record.updated_at.isoformat(),
                ]
            )
    return [
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        for row in rows
    ]


def _other_rows(
    rows: list[bytes],
    *,
    target_index: int,
) -> list[bytes]:
    return [row for index, row in enumerate(rows) if index != target_index]


def _get_slides(presentation_id: str) -> list[dict[str, Any]]:
    response = client.get(f"/api/v1/presentations/{presentation_id}/slides")
    assert response.status_code == 200
    return response.json()


def test_put_edits_only_target_slide_and_preserves_every_other_row(
    editing_environment: tuple[Database, Path],
) -> None:
    database, _ = editing_environment
    task = _complete_presentation()
    presentation_id = task["presentation_id"]
    before_slides = _get_slides(presentation_id)
    before_rows = _slide_rows_as_canonical_bytes(database)
    target = before_slides[1]

    edited = deepcopy(target["content"])
    edited["bullets"] = ["人工修订后的第一条要点", "只更新目标页面"]
    edited["speaker_notes"] = "面向评审者的单页编辑。"
    response = client.put(
        f"/api/v1/slides/{target['id']}",
        json=edited,
    )

    assert response.status_code == 200
    updated = response.json()
    assert updated["id"] == target["id"]
    assert updated["presentation_id"] == presentation_id
    assert updated["slide_index"] == target["slide_index"] == 1
    assert updated["layout_type"] == target["layout_type"] == "BULLET_LIST"
    assert updated["title"] == target["title"]
    assert updated["content"]["bullets"] == edited["bullets"]
    assert updated["content"]["speaker_notes"] == edited["speaker_notes"]
    assert updated["validation_status"] == "PASSED"
    assert updated["validation_messages"] == []
    assert datetime.fromisoformat(updated["updated_at"]) > datetime.fromisoformat(
        target["updated_at"]
    )

    after_rows = _slide_rows_as_canonical_bytes(database)
    assert _other_rows(after_rows, target_index=1) == _other_rows(
        before_rows,
        target_index=1,
    )
    assert after_rows[1] != before_rows[1]
    after_slides = _get_slides(presentation_id)
    assert after_slides[1] == updated


@pytest.mark.parametrize(
    ("change", "expected_field"),
    [
        (lambda content: content.update(title="模型不能改写的标题"), "title"),
        (
            lambda content: (
                content.pop("bullets"),
                content.update(
                    layout_type="TWO_COLUMN",
                    left_column=["左栏"],
                    right_column=["右栏"],
                ),
            ),
            "layout_type",
        ),
        (lambda content: content.update(slide_index=2), "slide_index"),
    ],
)
def test_put_rejects_outline_identity_changes_without_writing(
    editing_environment: tuple[Database, Path],
    change: Callable[[dict[str, Any]], Any],
    expected_field: str,
) -> None:
    database, _ = editing_environment
    task = _complete_presentation()
    slides = _get_slides(task["presentation_id"])
    before_rows = _slide_rows_as_canonical_bytes(database)
    target = slides[1]
    edited = deepcopy(target["content"])
    change(edited)

    response = client.put(f"/api/v1/slides/{target['id']}", json=edited)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "SLIDE_OUTLINE_MISMATCH"
    assert response.json()["error"]["details"] == {"mismatched_fields": [expected_field]}
    assert _slide_rows_as_canonical_bytes(database) == before_rows


@pytest.mark.parametrize(
    "mutation",
    [
        lambda content: content.update(layout_type="VIDEO"),
        lambda content: content.update(unexpected="不允许的额外字段"),
    ],
)
def test_put_rejects_unknown_layout_and_extra_fields(
    editing_environment: tuple[Database, Path],
    mutation: Callable[[dict[str, Any]], Any],
) -> None:
    database, _ = editing_environment
    task = _complete_presentation()
    slides = _get_slides(task["presentation_id"])
    before_rows = _slide_rows_as_canonical_bytes(database)
    target = slides[1]
    invalid = deepcopy(target["content"])
    mutation(invalid)

    response = client.put(f"/api/v1/slides/{target['id']}", json=invalid)

    assert response.status_code == 422
    assert _slide_rows_as_canonical_bytes(database) == before_rows


def test_put_reports_schema_valid_but_render_invalid_content_without_writing(
    editing_environment: tuple[Database, Path],
) -> None:
    database, _ = editing_environment
    task = _complete_presentation()
    slides = _get_slides(task["presentation_id"])
    before_rows = _slide_rows_as_canonical_bytes(database)
    target = slides[1]
    invalid = deepcopy(target["content"])
    invalid["bullets"] = [f"要点 {index}" for index in range(7)]

    response = client.put(f"/api/v1/slides/{target['id']}", json=invalid)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "SLIDE_VALIDATION_FAILED"
    assert "safe text capacity" in response.json()["error"]["details"]["errors"][0]
    assert _slide_rows_as_canonical_bytes(database) == before_rows


def test_regenerate_calls_provider_once_for_only_target_and_preserves_other_rows(
    editing_environment: tuple[Database, Path],
) -> None:
    database, _ = editing_environment
    provider = FakeProvider(payload=[None, None, None])
    app.dependency_overrides[get_llm_provider] = lambda: provider
    task = _complete_presentation()
    assert provider.calls == 2
    presentation_id = task["presentation_id"]
    before_slides = _get_slides(presentation_id)
    before_rows = _slide_rows_as_canonical_bytes(database)
    target = before_slides[2]

    response = client.post(f"/api/v1/slides/{target['id']}/regenerate")

    assert response.status_code == 200
    assert provider.calls == 3
    regenerated = response.json()
    assert regenerated["id"] == target["id"]
    assert regenerated["presentation_id"] == presentation_id
    assert regenerated["slide_index"] == target["slide_index"] == 2
    assert regenerated["layout_type"] == target["layout_type"] == "TWO_COLUMN"
    assert regenerated["title"] == target["title"]
    assert regenerated["content"] != target["content"]
    assert regenerated["content"]["left_column"]
    assert regenerated["content"]["right_column"]
    assert regenerated["validation_status"] == "PASSED"
    assert datetime.fromisoformat(regenerated["updated_at"]) > datetime.fromisoformat(
        target["updated_at"]
    )

    after_rows = _slide_rows_as_canonical_bytes(database)
    assert _other_rows(after_rows, target_index=2) == _other_rows(
        before_rows,
        target_index=2,
    )
    assert _get_slides(presentation_id)[2] == regenerated


def test_regenerate_rejects_provider_identity_change_without_writing(
    editing_environment: tuple[Database, Path],
) -> None:
    database, _ = editing_environment
    invalid_provider_slide = {
        "slide": {
            "slide_index": 1,
            "title": "Provider 擅自修改的标题",
            "layout_type": "BULLET_LIST",
            "bullets": ["这条内容不应写入数据库"],
        }
    }
    provider = FakeProvider(payload=[None, None, invalid_provider_slide])
    app.dependency_overrides[get_llm_provider] = lambda: provider
    task = _complete_presentation()
    slides = _get_slides(task["presentation_id"])
    before_rows = _slide_rows_as_canonical_bytes(database)

    response = client.post(f"/api/v1/slides/{slides[1]['id']}/regenerate")

    assert response.status_code == 422
    assert provider.calls == 3
    assert response.json()["error"]["code"] == "SLIDE_OUTLINE_MISMATCH"
    assert response.json()["error"]["details"] == {"mismatched_fields": ["title"]}
    assert _slide_rows_as_canonical_bytes(database) == before_rows


@pytest.mark.asyncio
async def test_regenerate_conflict_never_overwrites_a_newer_edit(
    editing_environment: tuple[Database, Path],
) -> None:
    database, _ = editing_environment
    task = _complete_presentation()
    slides = _get_slides(task["presentation_id"])
    target = slides[1]
    edited = deepcopy(target["content"])
    edited["bullets"] = ["在 Provider 调用期间完成的新编辑"]

    class RacingFakeProvider(FakeProvider):
        async def generate_structured(self, **kwargs: Any) -> Any:
            response = await super().generate_structured(**kwargs)
            if kwargs["response_model"] is RegeneratedSlide:
                other_database = Database(database.database_url)
                try:
                    SlideService(
                        provider=FakeProvider(),
                        database=other_database,
                    ).update_slide(UUID(target["id"]), edited)
                finally:
                    other_database.dispose()
            return response

    provider = RacingFakeProvider()
    service = SlideService(provider=provider, database=database)

    with pytest.raises(SlideConflictError):
        await service.regenerate_slide(UUID(target["id"]))

    persisted = _get_slides(task["presentation_id"])[1]
    assert persisted["content"]["bullets"] == edited["bullets"]


def test_export_rerenders_current_slides_into_new_reopenable_artifact(
    editing_environment: tuple[Database, Path],
) -> None:
    database, storage = editing_environment
    task = _complete_presentation()
    presentation_id = task["presentation_id"]
    original_artifact_id = task["artifact_id"]
    with database.session() as session:
        original_record = session.get(FileArtifactRecord, original_artifact_id)
        assert original_record is not None
        original_path = Path(original_record.file_path)
        original_bytes = original_path.read_bytes()
        original_metadata = (
            original_record.id,
            original_record.presentation_id,
            original_record.file_path,
            original_record.original_filename,
            original_record.created_at,
            original_record.file_size,
        )

    slides = _get_slides(presentation_id)
    edited = deepcopy(slides[1]["content"])
    edited["bullets"] = ["人工修订的导出要点", "新产物必须反映当前页面内容"]
    update = client.put(f"/api/v1/slides/{slides[1]['id']}", json=edited)
    assert update.status_code == 200

    exported = client.post(f"/api/v1/presentations/{presentation_id}/export")

    assert exported.status_code == 201
    artifact = exported.json()
    assert set(artifact) == {
        "id",
        "presentation_id",
        "original_filename",
        "created_at",
        "file_size",
        "download_url",
    }
    assert "file_path" not in artifact
    assert artifact["id"] != original_artifact_id
    assert artifact["presentation_id"] == presentation_id
    assert artifact["original_filename"] == "FastAPI 任务闭环.pptx"
    assert artifact["file_size"] > 0
    assert artifact["download_url"] == f"/api/v1/artifacts/{artifact['id']}/download"

    download = client.get(artifact["download_url"])
    assert download.status_code == 200
    assert download.content.startswith(b"PK")
    assert len(download.content) == artifact["file_size"]
    rendered = PptxPresentation(BytesIO(download.content))
    assert len(rendered.slides) == 5
    target_text = "\n".join(
        shape.text for shape in rendered.slides[1].shapes if getattr(shape, "has_text_frame", False)
    )
    assert "人工修订的导出要点" in target_text
    assert "新产物必须反映当前页面内容" in target_text

    with database.session() as session:
        records = session.scalars(
            select(FileArtifactRecord).order_by(FileArtifactRecord.created_at)
        ).all()
        assert len(records) == 2
        new_record = session.get(FileArtifactRecord, artifact["id"])
        assert new_record is not None
        assert new_record.file_size == len(download.content)
        assert Path(new_record.file_path).resolve().is_relative_to(storage.resolve())
        assert Path(new_record.file_path) != original_path
        preserved_original = session.get(FileArtifactRecord, original_artifact_id)
        assert preserved_original is not None
        assert (
            preserved_original.id,
            preserved_original.presentation_id,
            preserved_original.file_path,
            preserved_original.original_filename,
            preserved_original.created_at,
            preserved_original.file_size,
        ) == original_metadata
    assert original_path.read_bytes() == original_bytes
    assert client.get(f"/api/v1/tasks/{task['id']}").json()["artifact_id"] == artifact["id"]


def test_edit_endpoints_return_stable_not_found_errors(
    editing_environment: tuple[Database, Path],
) -> None:
    del editing_environment
    missing = uuid4()
    update_body = {
        "slide_index": 0,
        "title": "不存在的页面",
        "layout_type": "TITLE",
        "subtitle": "不会有任何写入",
    }

    updated = client.put(f"/api/v1/slides/{missing}", json=update_body)
    regenerated = client.post(f"/api/v1/slides/{missing}/regenerate")
    exported = client.post(f"/api/v1/presentations/{missing}/export")

    assert updated.status_code == regenerated.status_code == 404
    assert exported.status_code == 404
    assert updated.json()["error"]["code"] == "SLIDE_NOT_FOUND"
    assert regenerated.json()["error"]["code"] == "SLIDE_NOT_FOUND"
    assert exported.json()["error"]["code"] == "PRESENTATION_NOT_FOUND"
