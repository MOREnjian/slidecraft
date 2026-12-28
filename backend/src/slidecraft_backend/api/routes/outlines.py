from typing import Annotated

from fastapi import APIRouter, Depends

from slidecraft_backend.api.dependencies import get_outline_service
from slidecraft_backend.domain.outline import PresentationOutline
from slidecraft_backend.domain.schemas import PresentationRequest
from slidecraft_backend.services.outline_service import OutlineService

router = APIRouter(tags=["generation"])
OutlineServiceDependency = Annotated[OutlineService, Depends(get_outline_service)]


@router.post("/outlines", response_model=PresentationOutline)
async def generate_outline(
    request: PresentationRequest,
    service: OutlineServiceDependency,
) -> PresentationOutline:
    return await service.generate(request)
