from io import BytesIO

import pytest
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from slidecraft_backend.domain.enums import LayoutType
from slidecraft_backend.domain.slide_content import SlidePlan
from slidecraft_backend.rendering.presentation import (
    SLIDE_HEIGHT,
    SLIDE_WIDTH,
    OutputValidationError,
    PresentationRenderer,
    RenderValidationError,
)
from slidecraft_backend.rendering.registry import LayoutRegistry
from slidecraft_backend.rendering.validator import LayoutValidator
from tests.test_slide_planning_workflow import outline_data, slide_plan_data


def five_layout_plan() -> SlidePlan:
    outline = outline_data(5)
    return SlidePlan.model_validate(slide_plan_data(outline))


def test_registry_contains_all_five_required_layouts() -> None:
    registry = LayoutRegistry.default()

    assert registry.registered_layouts == frozenset(LayoutType)


def test_renderer_generates_reopenable_editable_pptx_for_all_layouts() -> None:
    plan = five_layout_plan()

    data = PresentationRenderer().render(plan)

    assert data.startswith(b"PK")
    assert len(data) > 20_000
    presentation = Presentation(BytesIO(data))
    assert len(presentation.slides) == 5
    assert presentation.slide_width == SLIDE_WIDTH
    assert presentation.slide_height == SLIDE_HEIGHT

    for expected, slide in zip(plan.slides, presentation.slides, strict=True):
        texts = [
            shape.text
            for shape in slide.shapes
            if getattr(shape, "has_text_frame", False) and shape.text.strip()
        ]
        assert expected.title in texts
        assert not any(shape.shape_type is MSO_SHAPE_TYPE.PICTURE for shape in slide.shapes)
        assert any(
            getattr(shape, "has_text_frame", False) and shape.text.strip() for shape in slide.shapes
        )


def test_rendered_shapes_stay_within_slide_boundaries() -> None:
    presentation = Presentation(BytesIO(PresentationRenderer().render(five_layout_plan())))

    for slide in presentation.slides:
        for shape in slide.shapes:
            assert shape.left >= 0
            assert shape.top >= 0
            assert shape.left + shape.width <= presentation.slide_width
            assert shape.top + shape.height <= presentation.slide_height


def test_chart_layout_contains_an_editable_chart_object() -> None:
    presentation = Presentation(BytesIO(PresentationRenderer().render(five_layout_plan())))

    chart_shapes = [shape for shape in presentation.slides[4].shapes if shape.has_chart]
    assert len(chart_shapes) == 1
    chart = chart_shapes[0].chart
    assert len(list(chart.plots[0].series)) == 1
    assert len(list(chart.plots[0].categories)) == 2


def test_validator_reports_unregistered_layout() -> None:
    errors = LayoutValidator(LayoutRegistry()).validate(five_layout_plan())

    assert len(errors) == 5
    assert all("unregistered layout" in error for error in errors)


def test_renderer_rejects_plan_when_no_layouts_are_registered() -> None:
    renderer = PresentationRenderer(registry=LayoutRegistry())

    with pytest.raises(RenderValidationError) as exc_info:
        renderer.render(five_layout_plan())

    assert exc_info.value.code == "RENDER_VALIDATION_FAILED"
    assert len(exc_info.value.details["errors"]) == 5


def test_validator_rejects_maximum_schema_bullet_density() -> None:
    plan = SlidePlan.model_validate(
        {
            "slides": [
                {
                    "slide_index": 0,
                    "title": "过长正文",
                    "layout_type": "BULLET_LIST",
                    "bullets": ["字" * 200 for _ in range(8)],
                }
            ]
        }
    )
    renderer = PresentationRenderer()

    errors = renderer.validator.validate(plan)

    assert any("safe text capacity" in error for error in errors)
    with pytest.raises(RenderValidationError):
        renderer.render(plan)


@pytest.mark.parametrize("data", [b"", b"not a pptx"])
def test_output_validation_rejects_empty_or_corrupt_data(data: bytes) -> None:
    with pytest.raises(OutputValidationError):
        PresentationRenderer.validate_output(data, expected_slide_count=1)


def test_output_validation_rejects_slide_count_mismatch() -> None:
    data = PresentationRenderer().render(five_layout_plan())

    with pytest.raises(OutputValidationError) as exc_info:
        PresentationRenderer.validate_output(data, expected_slide_count=3)

    assert exc_info.value.details == {"expected": 3, "actual": 5}
