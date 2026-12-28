from datetime import datetime
from uuid import UUID

from slidecraft_backend.domain.outline import PresentationOutline
from slidecraft_backend.domain.schemas import (
    DomainModel,
    PresentationRequest,
)


class TaskResponse(DomainModel):
    id: UUID
    status: str
    input: PresentationRequest
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    outline: PresentationOutline | None = None
    presentation_id: UUID | None = None
    artifact_id: UUID | None = None


class TaskSummaryResponse(DomainModel):
    id: UUID
    status: str
    input: PresentationRequest
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    presentation_id: UUID | None = None
    artifact_id: UUID | None = None


class TaskListResponse(DomainModel):
    items: list[TaskSummaryResponse]
    total: int
    limit: int
    offset: int


class ArtifactResponse(DomainModel):
    id: UUID
    presentation_id: UUID
    original_filename: str
    created_at: datetime
    file_size: int
    download_url: str
