from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator


class UTCDateTime(TypeDecorator[datetime]):
    """Store UTC as naive SQLite values and restore timezone awareness on reads."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, _: object) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("UTCDateTime requires a timezone-aware datetime.")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, _: object) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    pass


class GenerationTaskRecord(Base):
    __tablename__ = "generation_tasks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('QUEUED', 'ANALYZING', "
            "'AWAITING_OUTLINE_CONFIRMATION', 'GENERATING', "
            "'VALIDATING', 'EXPORTING', 'COMPLETED', "
            "'FAILED', 'INTERRUPTED')",
            name="ck_generation_tasks_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    input: Mapped[dict[str, Any]] = mapped_column(
        "input_json",
        JSON,
        nullable=False,
    )
    outline: Mapped[dict[str, Any] | None] = mapped_column(
        "outline_json",
        JSON,
        nullable=True,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime(),
        nullable=True,
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime(),
        nullable=True,
    )

    presentation: Mapped["PresentationRecord | None"] = relationship(
        back_populates="task",
        cascade="all, delete-orphan",
        uselist=False,
    )


class PresentationRecord(Base):
    __tablename__ = "presentations"
    __table_args__ = (
        CheckConstraint("slide_count > 0", name="ck_presentations_slide_count"),
        CheckConstraint(
            "status IN ('DRAFT', 'READY')",
            name="ck_presentations_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("generation_tasks.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    audience: Mapped[str] = mapped_column(String(200), nullable=False)
    purpose: Mapped[str] = mapped_column(String(500), nullable=False)
    theme: Mapped[str] = mapped_column(String(100), nullable=False)
    slide_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)

    task: Mapped[GenerationTaskRecord] = relationship(back_populates="presentation")
    slides: Mapped[list["SlideRecord"]] = relationship(
        back_populates="presentation",
        cascade="all, delete-orphan",
        order_by="SlideRecord.slide_index",
    )
    artifacts: Mapped[list["FileArtifactRecord"]] = relationship(
        back_populates="presentation",
        cascade="all, delete-orphan",
    )


class SlideRecord(Base):
    __tablename__ = "slides"
    __table_args__ = (
        UniqueConstraint(
            "presentation_id",
            "slide_index",
            name="uq_slides_presentation_index",
        ),
        CheckConstraint("slide_index >= 0", name="ck_slides_index"),
        CheckConstraint(
            "layout_type IN ('TITLE', 'BULLET_LIST', 'TWO_COLUMN', 'IMAGE_TEXT', 'CHART')",
            name="ck_slides_layout_type",
        ),
        CheckConstraint(
            "validation_status IN ('PENDING', 'PASSED', 'FAILED')",
            name="ck_slides_validation_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    presentation_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("presentations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    slide_index: Mapped[int] = mapped_column(Integer, nullable=False)
    layout_type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[dict[str, Any]] = mapped_column(
        "content_json",
        JSON,
        nullable=False,
    )
    validation_status: Mapped[str] = mapped_column(String(16), nullable=False)
    validation_messages: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)

    presentation: Mapped[PresentationRecord] = relationship(back_populates="slides")


class FileArtifactRecord(Base):
    __tablename__ = "file_artifacts"
    __table_args__ = (CheckConstraint("file_size > 0", name="ck_file_artifacts_file_size"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    presentation_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("presentations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)

    presentation: Mapped[PresentationRecord] = relationship(back_populates="artifacts")
