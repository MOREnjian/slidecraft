from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from slidecraft_backend.domain.enums import (
    LayoutType,
    PresentationStatus,
    TaskStatus,
    ValidationStatus,
)


class DomainModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class PresentationRequest(DomainModel):
    topic: str = Field(min_length=1, max_length=200)
    audience: str = Field(min_length=1, max_length=200)
    purpose: str = Field(min_length=1, max_length=500)
    slide_count: int = Field(ge=1, le=50)
    style: str = Field(default="简洁商务", min_length=1, max_length=100)


class GenerationTaskData(DomainModel):
    id: UUID
    status: TaskStatus
    input: PresentationRequest
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None


class PresentationData(DomainModel):
    id: UUID
    task_id: UUID
    title: str = Field(min_length=1, max_length=200)
    audience: str = Field(min_length=1, max_length=200)
    purpose: str = Field(min_length=1, max_length=500)
    theme: str = Field(default="default", min_length=1, max_length=100)
    slide_count: int = Field(ge=1, le=100)
    status: PresentationStatus = PresentationStatus.DRAFT
    created_at: datetime
    updated_at: datetime


class SlideData(DomainModel):
    id: UUID
    presentation_id: UUID
    slide_index: int = Field(ge=0)
    layout_type: LayoutType
    title: str = Field(min_length=1, max_length=200)
    content: dict[str, Any] = Field(default_factory=dict)
    validation_status: ValidationStatus = ValidationStatus.PENDING
    validation_messages: list[str] = Field(default_factory=list)
    updated_at: datetime


class FileArtifactData(DomainModel):
    id: UUID
    presentation_id: UUID
    file_path: str = Field(min_length=1, max_length=1000)
    original_filename: str = Field(min_length=1, max_length=255)
    created_at: datetime
    file_size: int = Field(gt=0)
