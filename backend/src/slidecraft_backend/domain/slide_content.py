from typing import Annotated, Literal

from pydantic import Field, model_validator

from slidecraft_backend.domain.enums import LayoutType
from slidecraft_backend.domain.outline import OutlinePoint
from slidecraft_backend.domain.schemas import DomainModel


class SlideContentBase(DomainModel):
    slide_index: int = Field(ge=0)
    title: str = Field(min_length=1, max_length=200)
    speaker_notes: str | None = Field(default=None, max_length=1500)


class TitleSlideContent(SlideContentBase):
    layout_type: Literal[LayoutType.TITLE] = LayoutType.TITLE
    subtitle: str = Field(min_length=1, max_length=300)


class BulletListSlideContent(SlideContentBase):
    layout_type: Literal[LayoutType.BULLET_LIST] = LayoutType.BULLET_LIST
    bullets: list[OutlinePoint] = Field(min_length=1, max_length=8)


class TwoColumnSlideContent(SlideContentBase):
    layout_type: Literal[LayoutType.TWO_COLUMN] = LayoutType.TWO_COLUMN
    left_column: list[OutlinePoint] = Field(min_length=1, max_length=6)
    right_column: list[OutlinePoint] = Field(min_length=1, max_length=6)


class ImageTextSlideContent(SlideContentBase):
    layout_type: Literal[LayoutType.IMAGE_TEXT] = LayoutType.IMAGE_TEXT
    image_placeholder_description: str = Field(min_length=1, max_length=500)
    bullets: list[OutlinePoint] = Field(min_length=1, max_length=6)


class ChartSeries(DomainModel):
    name: str = Field(min_length=1, max_length=100)
    values: list[float] = Field(min_length=2, max_length=12)


class ChartSlideContent(SlideContentBase):
    layout_type: Literal[LayoutType.CHART] = LayoutType.CHART
    chart_title: str = Field(min_length=1, max_length=200)
    chart_categories: list[OutlinePoint] = Field(min_length=2, max_length=12)
    chart_series: list[ChartSeries] = Field(min_length=1, max_length=3)

    @model_validator(mode="after")
    def require_matching_series_lengths(self) -> "ChartSlideContent":
        category_count = len(self.chart_categories)
        if any(len(series.values) != category_count for series in self.chart_series):
            raise ValueError("chart series values must match chart_categories length.")
        return self


SlideContent = Annotated[
    TitleSlideContent
    | BulletListSlideContent
    | TwoColumnSlideContent
    | ImageTextSlideContent
    | ChartSlideContent,
    Field(discriminator="layout_type"),
]


class SlidePlan(DomainModel):
    slides: list[SlideContent] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def require_sequential_slide_indexes(self) -> "SlidePlan":
        indexes = [slide.slide_index for slide in self.slides]
        if indexes != list(range(len(self.slides))):
            raise ValueError("slide_index must be sequential and start at 0.")
        return self


class RegeneratedSlide(DomainModel):
    """Provider response contract for regenerating exactly one target slide."""

    slide: SlideContent
