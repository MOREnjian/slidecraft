from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from slidecraft_backend.api.dependencies import (
    get_export_service,
    get_presentation_service,
)
from slidecraft_backend.api.schemas import ArtifactResponse
from slidecraft_backend.domain.schemas import FileArtifactData, PresentationData, SlideData
from slidecraft_backend.services.export_service import ExportService
from slidecraft_backend.services.presentation_service import PresentationService

router = APIRouter(tags=["presentations"])
PresentationServiceDependency = Annotated[
    PresentationService,
    Depends(get_presentation_service),
]
ExportServiceDependency = Annotated[
    ExportService,
    Depends(get_export_service),
]


@router.get(
    "/presentations/{presentation_id}",
    response_model=PresentationData,
)
async def get_presentation(
    presentation_id: UUID,
    service: PresentationServiceDependency,
) -> PresentationData:
    return service.get_presentation(presentation_id)


@router.get(
    "/presentations/{presentation_id}/slides",
    response_model=list[SlideData],
)
async def get_presentation_slides(
    presentation_id: UUID,
    service: PresentationServiceDependency,
) -> list[SlideData]:
    return service.get_slides(presentation_id)


@router.post(
    "/presentations/{presentation_id}/export",
    response_model=ArtifactResponse,
    status_code=201,
)
async def export_presentation(
    presentation_id: UUID,
    service: ExportServiceDependency,
) -> ArtifactResponse:
    artifact = service.export_presentation(presentation_id)
    return _artifact_response(artifact)


def _artifact_response(artifact: FileArtifactData) -> ArtifactResponse:
    return ArtifactResponse(
        id=artifact.id,
        presentation_id=artifact.presentation_id,
        original_filename=artifact.original_filename,
        created_at=artifact.created_at,
        file_size=artifact.file_size,
        download_url=f"/api/v1/artifacts/{artifact.id}/download",
    )
