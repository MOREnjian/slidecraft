from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from slidecraft_backend.api.dependencies import get_artifact_service
from slidecraft_backend.services.artifact_service import (
    PPTX_MEDIA_TYPE,
    ArtifactService,
)

router = APIRouter(tags=["artifacts"])
ArtifactServiceDependency = Annotated[ArtifactService, Depends(get_artifact_service)]


@router.get(
    "/artifacts/{artifact_id}/download",
    response_class=FileResponse,
    responses={
        200: {
            "description": "可编辑的 PowerPoint 文件",
            "content": {PPTX_MEDIA_TYPE: {}},
        }
    },
)
async def download_artifact(
    artifact_id: UUID,
    service: ArtifactServiceDependency,
) -> FileResponse:
    path, artifact = service.resolve_download(artifact_id)
    return FileResponse(
        path,
        media_type=PPTX_MEDIA_TYPE,
        filename=artifact.original_filename,
    )
