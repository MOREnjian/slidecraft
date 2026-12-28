import pytest
from pydantic import ValidationError

from slidecraft_backend.domain.enums import LayoutType
from slidecraft_backend.domain.slide_content import (
    BulletListSlideContent,
    ChartSlideContent,
    ImageTextSlideContent,
    SlidePlan,
    TitleSlideContent,
    TwoColumnSlideContent,
)


def test_discriminated_union_parses_all_supported_layouts() -> None:
    plan = SlidePlan.model_validate(
        {
            "slides": [
                {
                    "slide_index": 0,
                    "title": "标题",
                    "layout_type": "TITLE",
                    "subtitle": "副标题",
                },
                {
                    "slide_index": 1,
                    "title": "要点",
                    "layout_type": "BULLET_LIST",
                    "bullets": ["一", "二"],
                },
                {
                    "slide_index": 2,
                    "title": "双栏",
                    "layout_type": "TWO_COLUMN",
                    "left_column": ["左"],
                    "right_column": ["右"],
                },
                {
                    "slide_index": 3,
                    "title": "图文",
                    "layout_type": "IMAGE_TEXT",
                    "image_placeholder_description": "系统架构图占位",
                    "bullets": ["图注"],
                },
                {
                    "slide_index": 4,
                    "title": "图表",
                    "layout_type": "CHART",
                    "chart_title": "请求数量",
                    "chart_categories": ["一月", "二月"],
                    "chart_series": [{"name": "请求", "values": [10, 12]}],
                },
            ]
        }
    )

    assert [type(slide) for slide in plan.slides] == [
        TitleSlideContent,
        BulletListSlideContent,
        TwoColumnSlideContent,
        ImageTextSlideContent,
        ChartSlideContent,
    ]
    assert [slide.layout_type for slide in plan.slides] == list(LayoutType)


def test_bullet_layout_requires_bullets() -> None:
    with pytest.raises(ValidationError):
        SlidePlan.model_validate(
            {
                "slides": [
                    {
                        "slide_index": 0,
                        "title": "缺少要点",
                        "layout_type": "BULLET_LIST",
                    }
                ]
            }
        )


def test_chart_series_must_match_category_count() -> None:
    with pytest.raises(ValidationError, match="chart series values"):
        SlidePlan.model_validate(
            {
                "slides": [
                    {
                        "slide_index": 0,
                        "title": "图表",
                        "layout_type": "CHART",
                        "chart_title": "请求数量",
                        "chart_categories": ["一月", "二月", "三月"],
                        "chart_series": [
                            {"name": "请求", "values": [10, 12]},
                        ],
                    }
                ]
            }
        )


def test_slide_plan_requires_sequential_indexes() -> None:
    with pytest.raises(ValidationError, match="sequential"):
        SlidePlan.model_validate(
            {
                "slides": [
                    {
                        "slide_index": 1,
                        "title": "顺序错误",
                        "layout_type": "TITLE",
                        "subtitle": "副标题",
                    }
                ]
            }
        )
