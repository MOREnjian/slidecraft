from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from slidecraft_backend.domain.enums import LayoutType
from slidecraft_backend.domain.schemas import PresentationRequest, SlideData


def test_presentation_request_rejects_invalid_slide_count() -> None:
    with pytest.raises(ValidationError):
        PresentationRequest(
            topic="主题",
            audience="受众",
            purpose="目的",
            slide_count=0,
        )


def test_presentation_request_trims_text_fields() -> None:
    request = PresentationRequest(
        topic="  数据结构  ",
        audience="  本科生  ",
        purpose="  课程复习  ",
        slide_count=8,
        style="  学术风  ",
    )

    assert request.topic == "数据结构"
    assert request.audience == "本科生"
    assert request.purpose == "课程复习"
    assert request.style == "学术风"


def test_slide_content_is_restricted_to_registered_layouts() -> None:
    with pytest.raises(ValidationError):
        SlideData(
            id=uuid4(),
            presentation_id=uuid4(),
            slide_index=0,
            layout_type="ARBITRARY_PYTHON",
            title="非法布局",
            content={},
        )

    slide = SlideData(
        id=uuid4(),
        presentation_id=uuid4(),
        slide_index=0,
        layout_type=LayoutType.TITLE,
        title="合法标题页",
        content={"subtitle": "副标题"},
        updated_at=datetime.now(UTC),
    )
    assert slide.layout_type is LayoutType.TITLE
