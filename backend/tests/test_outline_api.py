from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from slidecraft_backend.api.dependencies import get_outline_service
from slidecraft_backend.main import app
from slidecraft_backend.providers.base import (
    ProviderNotConfiguredError,
    ProviderRequestError,
)
from slidecraft_backend.providers.fake import FakeProvider
from slidecraft_backend.services.outline_service import OutlineService

client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_dependency_overrides() -> Iterator[None]:
    yield
    app.dependency_overrides.clear()


def request_body(slide_count: int = 3) -> dict[str, object]:
    return {
        "topic": "FastAPI 测试",
        "audience": "Python 学习者",
        "purpose": "验证大纲接口",
        "slide_count": slide_count,
        "style": "简洁",
    }


def test_generate_outline_with_fake_provider() -> None:
    app.dependency_overrides[get_outline_service] = lambda: OutlineService(FakeProvider())

    response = client.post("/api/v1/outlines", json=request_body())

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "FastAPI 测试"
    assert len(body["slides"]) == 3
    assert [slide["slide_index"] for slide in body["slides"]] == [0, 1, 2]
    assert body["slides"][0]["layout_type"] == "TITLE"


def test_generate_outline_rejects_invalid_request_before_provider() -> None:
    app.dependency_overrides[get_outline_service] = lambda: OutlineService(FakeProvider())

    response = client.post("/api/v1/outlines", json=request_body(0))

    assert response.status_code == 422


def test_generate_outline_maps_provider_errors_to_stable_envelope() -> None:
    app.dependency_overrides[get_outline_service] = lambda: OutlineService(
        FakeProvider(payload=ProviderRequestError(429))
    )

    response = client.post("/api/v1/outlines", json=request_body())

    assert response.status_code == 502
    assert response.json() == {
        "error": {
            "code": "LLM_REQUEST_FAILED",
            "message": "模型服务返回 HTTP 429。",
            "details": {"provider_status": 429},
        }
    }


def test_generate_outline_returns_503_when_provider_is_not_configured() -> None:
    app.dependency_overrides[get_outline_service] = lambda: OutlineService(
        FakeProvider(payload=ProviderNotConfiguredError("缺少测试配置"))
    )

    response = client.post("/api/v1/outlines", json=request_body())

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "LLM_NOT_CONFIGURED"
