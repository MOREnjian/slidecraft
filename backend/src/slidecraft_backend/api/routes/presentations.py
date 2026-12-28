from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from slidecraft_backend.api.dependencies import get_presentation_service
from slidecraft_backend.domain.schemas import PresentationData, SlideData
from slidecraft_backend.services.presentation_service import PresentationService

router = APIRouter(tags=["presentations"])
PresentationServiceDependency = Annotated[
    PresentationService,
    Depends(get_presentation_service),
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
