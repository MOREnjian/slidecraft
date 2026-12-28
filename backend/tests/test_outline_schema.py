from typing import Any

import pytest
from pydantic import ValidationError

from slidecraft_backend.domain.enums import LayoutType
from slidecraft_backend.domain.outline import PresentationOutline


def outline_payload(count: int = 3) -> dict[str, Any]:
    layouts = [
        LayoutType.TITLE,
        LayoutType.BULLET_LIST,
        LayoutType.TWO_COLUMN,
        LayoutType.IMAGE_TEXT,
        LayoutType.CHART,
    ]
    return {
        "title": "测试演示文稿",
        "audience": "开发者",
        "purpose": "验证结构化输出",
        "narrative": "先提出问题，再解释核心内容，最后总结。",
        "slides": [
            {
                "slide_index": index,
                "title": f"第 {index + 1} 页",
                "key_message": f"第 {index + 1} 页的核心观点",
                "layout_type": layouts[index % len(layouts)].value,
                "key_points": ["要点一", "要点二"],
            }
            for index in range(count)
        ],
    }


def test_valid_outline_is_accepted() -> None:
    outline = PresentationOutline.model_validate(outline_payload())

    assert len(outline.slides) == 3
    assert [slide.slide_index for slide in outline.slides] == [0, 1, 2]
    assert outline.slides[0].layout_type is LayoutType.TITLE


@pytest.mark.parametrize("indexes", [[1, 2, 3], [0, 2, 3], [0, 1, 1]])
def test_non_sequential_slide_indexes_are_rejected(indexes: list[int]) -> None:
    payload = outline_payload()
    for slide, index in zip(payload["slides"], indexes, strict=True):
        slide["slide_index"] = index

    with pytest.raises(ValidationError, match="sequential"):
        PresentationOutline.model_validate(payload)


def test_unsupported_layout_is_rejected() -> None:
    payload = outline_payload()
    payload["slides"][1]["layout_type"] = "RUN_ARBITRARY_CODE"

    with pytest.raises(ValidationError):
        PresentationOutline.model_validate(payload)


def test_extra_model_fields_are_rejected() -> None:
    payload = outline_payload()
    payload["slides"][0]["python_code"] = "print('not allowed')"

    with pytest.raises(ValidationError, match="Extra inputs"):
        PresentationOutline.model_validate(payload)
