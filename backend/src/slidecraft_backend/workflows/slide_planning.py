import json
from enum import StrEnum
from typing import Any, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from pydantic import Field, ValidationError

from slidecraft_backend.domain.errors import ApplicationError
from slidecraft_backend.domain.outline import PresentationOutline
from slidecraft_backend.domain.schemas import DomainModel, PresentationRequest
from slidecraft_backend.domain.slide_content import SlidePlan
from slidecraft_backend.providers.base import (
    LLMProvider,
    LLMResponseValidationError,
)


class SlidePlanningStatus(StrEnum):
    READY = "READY"
    FAILED = "FAILED"


class SlidePlanningResult(DomainModel):
    task_id: UUID | None = None
    status: SlidePlanningStatus
    slides: SlidePlan | None = None
    validation_errors: list[str] = Field(default_factory=list)
    repair_attempts: int = 0
    error: str | None = None


class PlanningState(TypedDict, total=False):
    task_id: str | None
    request: dict[str, Any]
    outline: dict[str, Any]
    slides: list[dict[str, Any]]
    validation_errors: list[str]
    repair_attempts: int
    max_repair_attempts: int
    status: str
    error: str | None


class SlidePlanningWorkflow:
    """Plan structured slides after an outline has been confirmed."""

    plan_system_prompt = (
        "你是演示文稿页面规划器。根据已确认大纲生成每页可渲染的结构化内容。"
        "不得改变页数、slide_index、页面标题或 layout_type。"
        "每种布局只能使用其 Schema 允许的字段，不输出 HTML、代码或可执行指令。"
        "内容应适合幻灯片展示，避免把长段落塞进要点。"
    )
    repair_system_prompt = (
        "你是演示文稿结构修复器。你只修复校验错误，并返回完整的 SlidePlan。"
        "保持已确认的页数、slide_index、标题和 layout_type，不修改无错误页面。"
        "不得输出 Markdown、解释或可执行代码。"
    )

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider
        builder = StateGraph(PlanningState)
        builder.add_node("plan_slides", self._plan_slides)
        builder.add_node("validate_slides", self._validate_slides)
        builder.add_node("repair_slides", self._repair_slides)
        builder.add_node("finalize", self._finalize)
        builder.add_edge(START, "plan_slides")
        builder.add_edge("plan_slides", "validate_slides")
        builder.add_conditional_edges(
            "validate_slides",
            self._route_after_validation,
            {
                "repair": "repair_slides",
                "finalize": "finalize",
            },
        )
        builder.add_edge("repair_slides", "validate_slides")
        builder.add_edge("finalize", END)
        self.graph = builder.compile()

    async def run(
        self,
        *,
        task_id: UUID | None,
        request: PresentationRequest,
        outline: PresentationOutline,
        max_repairs: int = 1,
    ) -> SlidePlanningResult:
        if max_repairs not in {0, 1}:
            raise ValueError("max_repairs must be 0 or 1.")

        initial: PlanningState = {
            "task_id": str(task_id) if task_id else None,
            "request": request.model_dump(mode="json"),
            "outline": outline.model_dump(mode="json"),
            "validation_errors": [],
            "repair_attempts": 0,
            "max_repair_attempts": max_repairs,
            "status": SlidePlanningStatus.READY.value,
            "error": None,
        }
        final_state = await self.graph.ainvoke(initial)
        plan = (
            SlidePlan.model_validate(final_state["slides"])
            if final_state.get("status") == SlidePlanningStatus.READY.value
            else None
        )
        return SlidePlanningResult(
            task_id=task_id,
            status=SlidePlanningStatus(final_state["status"]),
            slides=plan,
            validation_errors=final_state.get("validation_errors", []),
            repair_attempts=final_state.get("repair_attempts", 0),
            error=final_state.get("error"),
        )

    async def _plan_slides(self, state: PlanningState) -> PlanningState:
        try:
            plan = await self.provider.generate_structured(
                system_prompt=self.plan_system_prompt,
                user_prompt=json.dumps(
                    {
                        "request": state["request"],
                        "confirmed_outline": state["outline"],
                    },
                    ensure_ascii=False,
                ),
                response_model=SlidePlan,
                context=state,
            )
        except LLMResponseValidationError as exc:
            return {
                "slides": [],
                "validation_errors": [exc.message],
                "error": None,
            }
        except ApplicationError as exc:
            return {"error": exc.message, "status": SlidePlanningStatus.FAILED.value}
        return {"slides": plan.model_dump(mode="json")}

    async def _repair_slides(self, state: PlanningState) -> PlanningState:
        attempts = state.get("repair_attempts", 0) + 1
        try:
            plan = await self.provider.generate_structured(
                system_prompt=self.repair_system_prompt,
                user_prompt=json.dumps(
                    {
                        "request": state["request"],
                        "confirmed_outline": state["outline"],
                        "previous_slides": state.get("slides", []),
                        "validation_errors": state.get("validation_errors", []),
                    },
                    ensure_ascii=False,
                ),
                response_model=SlidePlan,
                context=state,
            )
        except LLMResponseValidationError as exc:
            return {
                "repair_attempts": attempts,
                "slides": [],
                "validation_errors": [exc.message],
                "error": None,
            }
        except ApplicationError as exc:
            return {
                "repair_attempts": attempts,
                "error": exc.message,
                "status": SlidePlanningStatus.FAILED.value,
            }
        return {
            "repair_attempts": attempts,
            "slides": plan.model_dump(mode="json"),
            "error": None,
        }

    def _validate_slides(self, state: PlanningState) -> PlanningState:
        if state.get("error"):
            return {
                "validation_errors": [state["error"]],
                "status": SlidePlanningStatus.FAILED.value,
            }

        try:
            plan = SlidePlan.model_validate(state.get("slides", []))
        except ValidationError as exc:
            return {
                "validation_errors": self._format_validation_errors(exc),
            }

        outline = PresentationOutline.model_validate(state["outline"])
        errors = self._compare_with_outline(plan, outline)
        return {
            "slides": plan.model_dump(mode="json"),
            "validation_errors": errors,
        }

    def _route_after_validation(self, state: PlanningState) -> str:
        errors = state.get("validation_errors", [])
        attempts = state.get("repair_attempts", 0)
        max_repairs = state.get("max_repair_attempts", 1)
        if errors and not state.get("error") and attempts < max_repairs:
            return "repair"
        return "finalize"

    def _finalize(self, state: PlanningState) -> PlanningState:
        errors = state.get("validation_errors", [])
        error = state.get("error")
        if error or errors:
            message = error or "; ".join(errors)
            return {
                "status": SlidePlanningStatus.FAILED.value,
                "error": message,
            }
        return {
            "status": SlidePlanningStatus.READY.value,
            "error": None,
        }

    @staticmethod
    def _format_validation_errors(exc: ValidationError) -> list[str]:
        messages: list[str] = []
        for error in exc.errors()[:20]:
            location = ".".join(str(part) for part in error["loc"])
            messages.append(f"{location}: {error['msg']}")
        return messages

    @staticmethod
    def _compare_with_outline(
        plan: SlidePlan,
        outline: PresentationOutline,
    ) -> list[str]:
        errors: list[str] = []
        if len(plan.slides) != len(outline.slides):
            errors.append(
                f"页数不一致：大纲 {len(outline.slides)} 页，规划结果 {len(plan.slides)} 页"
            )
        for expected, actual in zip(outline.slides, plan.slides, strict=False):
            prefix = f"第 {expected.slide_index + 1} 页"
            if actual.slide_index != expected.slide_index:
                errors.append(f"{prefix} slide_index 与大纲不一致")
            if actual.layout_type is not expected.layout_type:
                errors.append(f"{prefix} layout_type 与大纲不一致")
            if actual.title != expected.title:
                errors.append(f"{prefix} title 与大纲不一致")
        return errors
