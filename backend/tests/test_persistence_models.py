from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from slidecraft_backend.domain.enums import LayoutType, PresentationStatus, TaskStatus
from slidecraft_backend.persistence.database import Database
from slidecraft_backend.persistence.orm import (
    FileArtifactRecord,
    GenerationTaskRecord,
    PresentationRecord,
    SlideRecord,
)


@pytest.fixture
def database(tmp_path: Path) -> Iterator[Database]:
    database = Database(f"sqlite:///{tmp_path / 'models-test.db'}")
    database.create_schema()
    yield database
    database.dispose()


def seed_presentation(database: Database) -> tuple[str, str]:
    now = datetime.now(UTC)
    task_id = str(uuid4())
    presentation_id = str(uuid4())
    with database.transaction() as session:
        session.add(
            GenerationTaskRecord(
                id=task_id,
                status=TaskStatus.QUEUED.value,
                input={
                    "topic": "测试",
                    "audience": "开发者",
                    "purpose": "验证关系",
                    "slide_count": 2,
                    "style": "简洁",
                },
                created_at=now,
                updated_at=now,
            )
        )
        session.add(
            PresentationRecord(
                id=presentation_id,
                task_id=task_id,
                title="测试演示文稿",
                audience="开发者",
                purpose="验证关系",
                theme="default",
                slide_count=2,
                status=PresentationStatus.DRAFT.value,
                created_at=now,
                updated_at=now,
            )
        )
        session.add_all(
            [
                SlideRecord(
                    id=str(uuid4()),
                    presentation_id=presentation_id,
                    slide_index=1,
                    layout_type=LayoutType.BULLET_LIST.value,
                    title="第二页",
                    content={"bullets": ["B"]},
                    validation_status="PENDING",
                    validation_messages=[],
                    updated_at=now,
                ),
                SlideRecord(
                    id=str(uuid4()),
                    presentation_id=presentation_id,
                    slide_index=0,
                    layout_type=LayoutType.TITLE.value,
                    title="第一页",
                    content={"subtitle": "副标题"},
                    validation_status="PENDING",
                    validation_messages=[],
                    updated_at=now,
                ),
                FileArtifactRecord(
                    id=str(uuid4()),
                    presentation_id=presentation_id,
                    file_path="artifacts/test.pptx",
                    original_filename="test.pptx",
                    created_at=now,
                    file_size=1024,
                ),
            ]
        )
    return task_id, presentation_id


def test_relationships_load_json_and_ordered_slides(database: Database) -> None:
    task_id, _ = seed_presentation(database)

    with database.session() as session:
        task = session.scalar(
            select(GenerationTaskRecord).where(GenerationTaskRecord.id == task_id)
        )

        assert task is not None
        assert task.presentation is not None
        assert [slide.slide_index for slide in task.presentation.slides] == [0, 1]
        assert task.presentation.slides[0].content == {"subtitle": "副标题"}
        assert task.presentation.artifacts[0].file_size == 1024
        assert task.input["topic"] == "测试"


def test_duplicate_slide_index_is_rejected_by_database(database: Database) -> None:
    _, presentation_id = seed_presentation(database)

    with pytest.raises(IntegrityError), database.transaction() as session:
        session.add(
            SlideRecord(
                id=str(uuid4()),
                presentation_id=presentation_id,
                slide_index=0,
                layout_type=LayoutType.TITLE.value,
                title="重复页",
                content={},
                validation_status="PENDING",
                validation_messages=[],
                updated_at=datetime.now(UTC),
            )
        )


def test_foreign_key_is_enforced_by_sqlite(database: Database) -> None:
    with pytest.raises(IntegrityError), database.transaction() as session:
        session.add(
            PresentationRecord(
                id=str(uuid4()),
                task_id=str(uuid4()),
                title="孤立演示文稿",
                audience="无人",
                purpose="验证外键",
                theme="default",
                slide_count=1,
                status=PresentationStatus.DRAFT.value,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
