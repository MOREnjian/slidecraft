from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from slidecraft_backend.api.dependencies import get_slide_service
from slidecraft_backend.domain.schemas import SlideData
from slidecraft_backend.domain.slide_content import SlideContent
from slidecraft_backend.services.slide_service import SlideService

router = APIRouter(tags=["slides"])
SlideServiceDependency = Annotated[
    SlideService,
    Depends(get_slide_service),
]


@router.put("/slides/{slide_id}", response_model=SlideData)
async def update_slide(
    slide_id: UUID,
    content: SlideContent,
    service: SlideServiceDependency,
) -> SlideData:
    return service.update_slide(slide_id, content)


@router.post("/slides/{slide_id}/regenerate", response_model=SlideData)
async def regenerate_slide(
    slide_id: UUID,
    service: SlideServiceDependency,
) -> SlideData:
    return await service.regenerate_slide(slide_id)
