from pathlib import Path
from uuid import UUID

from slidecraft_backend.domain.enums import (
    TERMINAL_TASK_STATUSES,
    InvalidTaskStateTransition,
    TaskStatus,
)
from slidecraft_backend.domain.errors import ApplicationError
from slidecraft_backend.domain.outline import PresentationOutline
from slidecraft_backend.domain.schemas import GenerationTaskData
from slidecraft_backend.providers.base import LLMProvider
from slidecraft_backend.rendering.presentation import PresentationRenderer
from slidecraft_backend.services.artifact_service import ArtifactService
from slidecraft_backend.services.outline_service import OutlineService
from slidecraft_backend.services.presentation_service import PresentationService
from slidecraft_backend.services.task_service import TaskService
from slidecraft_backend.workflows.slide_planning import (
    SlidePlanningStatus,
    SlidePlanningWorkflow,
)


class TaskStateConflictError(ApplicationError):
    code = "TASK_STATE_CONFLICT"
    http_status = 409

    def __init__(self, current: TaskStatus, target: TaskStatus) -> None:
        super().__init__(
            "当前任务状态不允许执行该操作。",
            details={"current": current.value, "requested": target.value},
        )


class GenerationFailedError(ApplicationError):
    code = "GENERATION_FAILED"
    http_status = 422


class GenerationOrchestrator:
    """Coordinate the persisted outline, planning, rendering, and export steps."""

    def __init__(
        self,
        *,
        provider: LLMProvider,
        database,
        artifact_storage_dir: str | Path,
        renderer: PresentationRenderer | None = None,
    ) -> None:
        self.tasks = TaskService(database)
        self.outline_service = OutlineService(provider)
        self.workflow = SlidePlanningWorkflow(provider)
        self.presentations = PresentationService(database)
        self.artifacts = ArtifactService(database, artifact_storage_dir)
        self.renderer = renderer or PresentationRenderer()

    async def generate_outline(self, task_id: UUID) -> None:
        try:
            task = self.tasks.transition_task(task_id, TaskStatus.ANALYZING)
            outline = await self.outline_service.generate(task.input)
            self.tasks.save_outline(task_id, outline)
            self.tasks.transition_task(
                task_id,
                TaskStatus.AWAITING_OUTLINE_CONFIRMATION,
            )
        except Exception as exc:  # noqa: BLE001 - background failures must reach persisted task state
            self._mark_failed(task_id, exc)

    def prepare_confirmation(
        self,
        task_id: UUID,
        outline: PresentationOutline,
    ) -> tuple[GenerationTaskData, PresentationOutline]:
        try:
            return self.tasks.claim_outline_confirmation(task_id, outline)
        except InvalidTaskStateTransition as exc:
            raise TaskStateConflictError(exc.current, exc.target) from exc

    async def generate_presentation(
        self,
        task_id: UUID,
        outline: PresentationOutline,
    ) -> None:
        try:
            task = self.tasks.get_task(task_id)
            result = await self.workflow.run(
                task_id=task_id,
                request=task.input,
                outline=outline,
            )
            if result.status is not SlidePlanningStatus.READY or result.slides is None:
                raise GenerationFailedError(result.error or "页面规划未通过校验。")

            self.tasks.transition_task(task_id, TaskStatus.VALIDATING)
            presentation = self.presentations.save_plan(
                task_id=task_id,
                outline=outline,
                plan=result.slides,
                theme=task.input.style,
            )
            self.tasks.transition_task(task_id, TaskStatus.EXPORTING)
            pptx = self.renderer.render(result.slides)
            self.artifacts.store_pptx(
                presentation_id=presentation.id,
                title=outline.title,
                data=pptx,
            )
            self.presentations.mark_ready(presentation.id)
            self.tasks.transition_task(task_id, TaskStatus.COMPLETED)
        except Exception as exc:  # noqa: BLE001 - background failures must reach persisted task state
            self._mark_failed(task_id, exc)

    def _mark_failed(self, task_id: UUID, exc: Exception) -> None:
        message = (
            exc.message
            if isinstance(exc, ApplicationError)
            else "任务执行过程中发生内部错误，请稍后重试。"
        )
        try:
            current = self.tasks.get_task(task_id)
            if current.status in TERMINAL_TASK_STATUSES:
                return
            self.tasks.transition_task(
                task_id,
                TaskStatus.FAILED,
                error_message=message,
            )
        except Exception:  # noqa: BLE001 - never mask the original background failure
            # Preserve the original failure path without exposing exception details.
            return
