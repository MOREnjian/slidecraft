import math

from slidecraft_backend.domain.slide_content import (
    BulletListSlideContent,
    ChartSlideContent,
    ImageTextSlideContent,
    SlideContentBase,
    SlidePlan,
    TitleSlideContent,
    TwoColumnSlideContent,
)
from slidecraft_backend.rendering.registry import LayoutRegistry


class LayoutValidator:
    """Validate renderer prerequisites before creating editable shapes."""

    def __init__(self, registry: LayoutRegistry) -> None:
        self.registry = registry

    def validate(self, plan: SlidePlan) -> list[str]:
        errors: list[str] = []
        checked = SlidePlan.model_validate(plan.model_dump(mode="json"))
        if not checked.slides:
            errors.append("Slide plan must contain at least one slide.")

        for slide in checked.slides:
            errors.extend(self.validate_slide(slide))
        return errors

    def validate_slide(self, slide: SlideContentBase) -> list[str]:
        errors: list[str] = []
        if not self.registry.has_layout(slide.layout_type):
            errors.append(
                f"Slide {slide.slide_index + 1} uses unregistered layout {slide.layout_type.value}."
            )
        if not slide.title.strip():
            errors.append(f"Slide {slide.slide_index + 1} title is empty.")
            return errors
        errors.extend(self._validate_capacity(slide))
        return errors

    @staticmethod
    def _validate_capacity(slide: SlideContentBase) -> list[str]:
        index = f"Slide {slide.slide_index + 1}"
        errors: list[str] = []
        if isinstance(slide, TitleSlideContent):
            if len(slide.title) > 80 or len(slide.subtitle) > 180:
                errors.append(f"{index} title layout text exceeds safe capacity.")
        elif isinstance(slide, BulletListSlideContent):
            if len(slide.bullets) > 6 or sum(map(len, slide.bullets)) > 420:
                errors.append(f"{index} bullet list exceeds safe text capacity.")
        elif isinstance(slide, TwoColumnSlideContent):
            if sum(map(len, slide.left_column)) > 220 or sum(map(len, slide.right_column)) > 220:
                errors.append(f"{index} two-column text exceeds safe capacity.")
        elif isinstance(slide, ImageTextSlideContent):
            if len(slide.image_placeholder_description) > 120 or sum(map(len, slide.bullets)) > 260:
                errors.append(f"{index} image-text content exceeds safe capacity.")
        elif isinstance(slide, ChartSlideContent):
            values = [value for series in slide.chart_series for value in series.values]
            if (
                len(slide.chart_title) > 80
                or len(slide.chart_categories) > 6
                or any(not math.isfinite(value) for value in values)
            ):
                errors.append(f"{index} chart contains oversized or non-finite data.")
        return errors
