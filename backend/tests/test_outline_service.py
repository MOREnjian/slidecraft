import pytest

from slidecraft_backend.domain.outline import PresentationOutline
from slidecraft_backend.domain.schemas import PresentationRequest
from slidecraft_backend.providers.base import LLMResponseValidationError
from slidecraft_backend.providers.fake import FakeProvider
from slidecraft_backend.services.outline_service import (
    OutlineService,
    OutlineValidationError,
)
from tests.test_outline_schema import outline_payload


def request_data(slide_count: int = 3) -> PresentationRequest:
    return PresentationRequest(
        topic="数据库事务",
        audience="Java 初学者",
        purpose="理解事务与回滚",
        slide_count=slide_count,
        style="技术讲解",
    )


@pytest.mark.asyncio
async def test_fake_provider_generates_offline_outline() -> None:
    service = OutlineService(FakeProvider())

    outline = await service.generate(request_data(4))

    assert isinstance(outline, PresentationOutline)
    assert len(outline.slides) == 4
    assert [slide.slide_index for slide in outline.slides] == [0, 1, 2, 3]
    assert outline.audience == "Java 初学者"
    assert outline.purpose == "理解事务与回滚"


@pytest.mark.asyncio
async def test_outline_service_rejects_wrong_slide_count() -> None:
    provider = FakeProvider(payload=[outline_payload(2), outline_payload(2)])
    service = OutlineService(provider)

    with pytest.raises(OutlineValidationError) as exc_info:
        await service.generate(request_data(3))

    assert exc_info.value.details == {"expected": 3, "actual": 2}
    assert provider.calls == 2


@pytest.mark.asyncio
async def test_outline_service_repairs_wrong_slide_count_once() -> None:
    provider = FakeProvider(payload=[outline_payload(2), outline_payload(3)])

    outline = await OutlineService(provider).generate(request_data(3))

    assert len(outline.slides) == 3
    assert provider.calls == 2


@pytest.mark.asyncio
async def test_outline_service_preserves_authoritative_request_fields() -> None:
    payload = outline_payload(3)
    payload["audience"] = "模型擅自改写的受众"
    payload["purpose"] = "模型擅自改写的目标"
    service = OutlineService(FakeProvider(payload=payload))
    request = request_data(3)

    outline = await service.generate(request)

    assert outline.audience == request.audience
    assert outline.purpose == request.purpose


@pytest.mark.asyncio
async def test_fake_provider_invalid_payload_is_reported() -> None:
    provider = FakeProvider(payload=[{"title": "内容不完整"}, {"title": "内容仍不完整"}])
    service = OutlineService(provider)

    with pytest.raises(LLMResponseValidationError):
        await service.generate(request_data())
    assert provider.calls == 2


@pytest.mark.asyncio
async def test_outline_service_repairs_invalid_payload_once() -> None:
    provider = FakeProvider(payload=[{"title": "内容不完整"}, outline_payload(3)])

    outline = await OutlineService(provider).generate(request_data(3))

    assert len(outline.slides) == 3
    assert provider.calls == 2
