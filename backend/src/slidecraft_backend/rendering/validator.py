from slidecraft_backend.domain.slide_content import SlidePlan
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
            if not self.registry.has_layout(slide.layout_type):
                errors.append(
                    f"Slide {slide.slide_index + 1} uses unregistered layout "
                    f"{slide.layout_type.value}."
                )
            if not slide.title.strip():
                errors.append(f"Slide {slide.slide_index + 1} title is empty.")
        return errors
