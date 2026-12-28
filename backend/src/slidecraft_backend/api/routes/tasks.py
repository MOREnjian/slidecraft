from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query

from slidecraft_backend.api.dependencies import (
    get_artifact_service,
    get_generation_orchestrator,
    get_presentation_service,
    get_task_service,
)
from slidecraft_backend.api.schemas import (
    TaskListResponse,
    TaskResponse,
    TaskSummaryResponse,
)
from slidecraft_backend.domain.outline import PresentationOutline
from slidecraft_backend.domain.schemas import (
    GenerationTaskData,
    PresentationRequest,
)
from slidecraft_backend.services.artifact_service import ArtifactService
from slidecraft_backend.services.generation_service import GenerationOrchestrator
from slidecraft_backend.services.presentation_service import PresentationService
from slidecraft_backend.services.task_service import TaskService

router = APIRouter(tags=["generation"])
TaskServiceDependency = Annotated[TaskService, Depends(get_task_service)]
PresentationServiceDependency = Annotated[
    PresentationService,
    Depends(get_presentation_service),
]
ArtifactServiceDependency = Annotated[ArtifactService, Depends(get_artifact_service)]
OrchestratorDependency = Annotated[
    GenerationOrchestrator,
    Depends(get_generation_orchestrator),
]


@router.post("/tasks", response_model=TaskResponse, status_code=202)
async def create_task(
    request: PresentationRequest,
    background_tasks: BackgroundTasks,
    service: TaskServiceDependency,
    orchestrator: OrchestratorDependency,
) -> TaskResponse:
    task = service.create_task(request)
    background_tasks.add_task(orchestrator.generate_outline, task.id)
    return _task_response(task)


@router.get("/tasks", response_model=TaskListResponse)
async def list_tasks(
    service: TaskServiceDependency,
    presentations: PresentationServiceDependency,
    artifacts: ArtifactServiceDependency,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TaskListResponse:
    tasks, total = service.list_tasks(limit=limit, offset=offset)
    items: list[TaskSummaryResponse] = []
    for task in tasks:
        presentation = presentations.get_for_task(task.id)
        artifact = artifacts.get_latest_for_task(task.id)
        items.append(
            TaskSummaryResponse(
                **task.model_dump(),
                presentation_id=presentation.id if presentation else None,
                artifact_id=artifact.id if artifact else None,
            )
        )
    return TaskListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: UUID,
    service: TaskServiceDependency,
    presentations: PresentationServiceDependency,
    artifacts: ArtifactServiceDependency,
) -> TaskResponse:
    task = service.get_task(task_id)
    outline = service.get_outline(task_id)
    presentation = presentations.get_for_task(task_id)
    artifact = artifacts.get_latest_for_task(task_id)
    return _task_response(
        task,
        outline=outline,
        presentation_id=presentation.id if presentation else None,
        artifact_id=artifact.id if artifact else None,
    )


@router.post(
    "/tasks/{task_id}/confirm-outline",
    response_model=TaskResponse,
    status_code=202,
)
async def confirm_outline(
    task_id: UUID,
    outline: PresentationOutline,
    background_tasks: BackgroundTasks,
    service: TaskServiceDependency,
    orchestrator: OrchestratorDependency,
) -> TaskResponse:
    task, confirmed = orchestrator.prepare_confirmation(task_id, outline)
    background_tasks.add_task(
        orchestrator.generate_presentation,
        task.id,
        confirmed,
    )
    return _task_response(task, outline=confirmed)


def _task_response(
    task: GenerationTaskData,
    *,
    outline: PresentationOutline | None = None,
    presentation_id: UUID | None = None,
    artifact_id: UUID | None = None,
) -> TaskResponse:
    return TaskResponse(
        **task.model_dump(),
        outline=outline,
        presentation_id=presentation_id,
        artifact_id=artifact_id,
    )
