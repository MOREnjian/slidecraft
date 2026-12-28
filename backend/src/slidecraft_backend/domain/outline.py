from typing import Annotated

from pydantic import Field, StringConstraints, model_validator

from slidecraft_backend.domain.enums import LayoutType
from slidecraft_backend.domain.schemas import DomainModel

OutlinePoint = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
]


class OutlineSlide(DomainModel):
    slide_index: int = Field(ge=0)
    title: str = Field(min_length=1, max_length=200)
    key_message: str = Field(min_length=1, max_length=500)
    layout_type: LayoutType
    key_points: list[OutlinePoint] = Field(min_length=1, max_length=6)


class PresentationOutline(DomainModel):
    title: str = Field(min_length=1, max_length=200)
    audience: str = Field(min_length=1, max_length=200)
    purpose: str = Field(min_length=1, max_length=500)
    narrative: str = Field(min_length=1, max_length=1500)
    slides: list[OutlineSlide] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def require_sequential_slide_indexes(self) -> "PresentationOutline":
        indexes = [slide.slide_index for slide in self.slides]
        if indexes != list(range(len(self.slides))):
            raise ValueError("slide_index must be sequential and start at 0.")
        return self
