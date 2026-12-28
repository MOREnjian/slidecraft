from typing import Any

import pytest

from slidecraft_backend.domain.outline import PresentationOutline
from slidecraft_backend.domain.schemas import PresentationRequest
from slidecraft_backend.providers.base import ProviderTimeoutError
from slidecraft_backend.providers.fake import FakeProvider
from slidecraft_backend.workflows.slide_planning import (
    SlidePlanningStatus,
    SlidePlanningWorkflow,
)
from tests.test_outline_schema import outline_payload


def request_data(slide_count: int = 5) -> PresentationRequest:
    return PresentationRequest(
        topic="LangGraph 工作流",
        audience="后端开发者",
        purpose="理解状态图与有限修复",
        slide_count=slide_count,
        style="技术讲解",
    )


def outline_data(count: int = 5) -> PresentationOutline:
    return PresentationOutline.model_validate(outline_payload(count))


def slide_plan_data(outline: PresentationOutline) -> dict[str, Any]:
    slides: list[dict[str, Any]] = []
    for item in outline.slides:
        base: dict[str, Any] = {
            "slide_index": item.slide_index,
            "title": item.title,
            "layout_type": item.layout_type.value,
        }
        if item.layout_type.value == "TITLE":
            base["subtitle"] = item.key_message
        elif item.layout_type.value == "BULLET_LIST":
            base["bullets"] = item.key_points
        elif item.layout_type.value == "TWO_COLUMN":
            base["left_column"] = ["左栏内容"]
            base["right_column"] = ["右栏内容"]
        elif item.layout_type.value == "IMAGE_TEXT":
            base["image_placeholder_description"] = "架构图占位"
            base["bullets"] = item.key_points
        elif item.layout_type.value == "CHART":
            base["chart_title"] = "示例图表"
            base["chart_categories"] = ["阶段一", "阶段二"]
            base["chart_series"] = [{"name": "数值", "values": [1, 2]}]
        slides.append(base)
    return {"slides": slides}


@pytest.mark.asyncio
async def test_workflow_normal_path_uses_fake_provider_without_repair() -> None:
    provider = FakeProvider()
    workflow = SlidePlanningWorkflow(provider)

    result = await workflow.run(
        task_id=None,
        request=request_data(),
        outline=outline_data(),
    )

    assert result.status is SlidePlanningStatus.READY
    assert result.slides is not None
    assert len(result.slides.slides) == 5
    assert result.validation_errors == []
    assert result.repair_attempts == 0
    assert provider.calls == 1


@pytest.mark.asyncio
async def test_semantic_error_is_repaired_once() -> None:
    outline = outline_data()
    invalid = slide_plan_data(outline)
    invalid["slides"][1]["title"] = "模型擅自修改的标题"
    valid = slide_plan_data(outline)
    provider = FakeProvider(payload=[invalid, valid])
    workflow = SlidePlanningWorkflow(provider)

    result = await workflow.run(
        task_id=None,
        request=request_data(),
        outline=outline,
    )

    assert result.status is SlidePlanningStatus.READY
    assert result.repair_attempts == 1
    assert result.validation_errors == []
    assert provider.calls == 2


@pytest.mark.asyncio
async def test_repair_cannot_mutate_unaffected_slides() -> None:
    outline = outline_data()
    invalid = slide_plan_data(outline)
    invalid["slides"][1]["title"] = "模型擅自修改的标题"
    original_unaffected = invalid["slides"][4]["chart_series"]
    repair = slide_plan_data(outline)
    repair["slides"][4]["chart_series"] = [{"name": "被偷偷改写的系列", "values": [9, 9]}]
    provider = FakeProvider(payload=[invalid, repair])

    result = await SlidePlanningWorkflow(provider).run(
        task_id=None,
        request=request_data(),
        outline=outline,
    )

    assert result.status is SlidePlanningStatus.READY
    assert result.slides is not None
    repaired_slide = result.slides.slides[4].model_dump(mode="json")
    assert repaired_slide["chart_series"] == original_unaffected


@pytest.mark.asyncio
async def test_schema_error_is_repaired_once() -> None:
    outline = outline_data()
    invalid = {"slides": []}
    valid = slide_plan_data(outline)
    provider = FakeProvider(payload=[invalid, valid])
    workflow = SlidePlanningWorkflow(provider)

    result = await workflow.run(
        task_id=None,
        request=request_data(),
        outline=outline,
    )

    assert result.status is SlidePlanningStatus.READY
    assert result.repair_attempts == 1
    assert provider.calls == 2


@pytest.mark.asyncio
async def test_repair_budget_exhaustion_terminates_as_failed() -> None:
    outline = outline_data()
    invalid = slide_plan_data(outline)
    invalid["slides"][0]["title"] = "错误标题"
    provider = FakeProvider(payload=[invalid, invalid])
    workflow = SlidePlanningWorkflow(provider)

    result = await workflow.run(
        task_id=None,
        request=request_data(),
        outline=outline,
    )

    assert result.status is SlidePlanningStatus.FAILED
    assert result.slides is None
    assert result.repair_attempts == 1
    assert provider.calls == 2
    assert any("title" in error for error in result.validation_errors)


@pytest.mark.asyncio
async def test_zero_repair_budget_fails_without_second_call() -> None:
    outline = outline_data()
    invalid = slide_plan_data(outline)
    invalid["slides"][0]["title"] = "错误标题"
    provider = FakeProvider(payload=invalid)
    workflow = SlidePlanningWorkflow(provider)

    result = await workflow.run(
        task_id=None,
        request=request_data(),
        outline=outline,
        max_repairs=0,
    )

    assert result.status is SlidePlanningStatus.FAILED
    assert result.repair_attempts == 0
    assert provider.calls == 1


@pytest.mark.asyncio
async def test_initial_provider_failure_ends_graph() -> None:
    provider = FakeProvider(payload=ProviderTimeoutError("模型超时"))
    workflow = SlidePlanningWorkflow(provider)

    result = await workflow.run(
        task_id=None,
        request=request_data(),
        outline=outline_data(),
    )

    assert result.status is SlidePlanningStatus.FAILED
    assert result.error == "模型超时"
    assert result.repair_attempts == 0
    assert provider.calls == 1


@pytest.mark.asyncio
async def test_repair_provider_failure_ends_graph() -> None:
    outline = outline_data()
    invalid = slide_plan_data(outline)
    invalid["slides"][0]["title"] = "错误标题"
    provider = FakeProvider(
        payload=[
            invalid,
            ProviderTimeoutError("修复请求超时"),
        ]
    )
    workflow = SlidePlanningWorkflow(provider)

    result = await workflow.run(
        task_id=None,
        request=request_data(),
        outline=outline,
    )

    assert result.status is SlidePlanningStatus.FAILED
    assert result.error == "修复请求超时"
    assert result.repair_attempts == 1
    assert provider.calls == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("max_repairs", [-1, 2])
async def test_workflow_rejects_unbounded_retry_configuration(
    max_repairs: int,
) -> None:
    workflow = SlidePlanningWorkflow(FakeProvider())

    with pytest.raises(ValueError, match="0 or 1"):
        await workflow.run(
            task_id=None,
            request=request_data(),
            outline=outline_data(),
            max_repairs=max_repairs,
        )
