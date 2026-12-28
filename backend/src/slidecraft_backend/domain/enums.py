from enum import StrEnum


class TaskStatus(StrEnum):
    QUEUED = "QUEUED"
    ANALYZING = "ANALYZING"
    AWAITING_OUTLINE_CONFIRMATION = "AWAITING_OUTLINE_CONFIRMATION"
    GENERATING = "GENERATING"
    VALIDATING = "VALIDATING"
    EXPORTING = "EXPORTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    INTERRUPTED = "INTERRUPTED"


class PresentationStatus(StrEnum):
    DRAFT = "DRAFT"
    READY = "READY"


class LayoutType(StrEnum):
    TITLE = "TITLE"
    BULLET_LIST = "BULLET_LIST"
    TWO_COLUMN = "TWO_COLUMN"
    IMAGE_TEXT = "IMAGE_TEXT"
    CHART = "CHART"


class ValidationStatus(StrEnum):
    PENDING = "PENDING"
    PASSED = "PASSED"
    FAILED = "FAILED"


TERMINAL_TASK_STATUSES = frozenset(
    {
        TaskStatus.COMPLETED,
        TaskStatus.FAILED,
        TaskStatus.INTERRUPTED,
    }
)

RUNNING_TASK_STATUSES = frozenset(
    {
        TaskStatus.ANALYZING,
        TaskStatus.GENERATING,
        TaskStatus.VALIDATING,
        TaskStatus.EXPORTING,
    }
)

ALLOWED_TASK_TRANSITIONS: dict[TaskStatus, frozenset[TaskStatus]] = {
    TaskStatus.QUEUED: frozenset({TaskStatus.ANALYZING}),
    TaskStatus.ANALYZING: frozenset(
        {
            TaskStatus.AWAITING_OUTLINE_CONFIRMATION,
            TaskStatus.FAILED,
            TaskStatus.INTERRUPTED,
        }
    ),
    TaskStatus.AWAITING_OUTLINE_CONFIRMATION: frozenset(
        {
            TaskStatus.GENERATING,
            TaskStatus.FAILED,
        }
    ),
    TaskStatus.GENERATING: frozenset(
        {
            TaskStatus.VALIDATING,
            TaskStatus.FAILED,
            TaskStatus.INTERRUPTED,
        }
    ),
    TaskStatus.VALIDATING: frozenset(
        {
            TaskStatus.EXPORTING,
            TaskStatus.FAILED,
            TaskStatus.INTERRUPTED,
        }
    ),
    TaskStatus.EXPORTING: frozenset(
        {
            TaskStatus.COMPLETED,
            TaskStatus.FAILED,
            TaskStatus.INTERRUPTED,
        }
    ),
    TaskStatus.COMPLETED: frozenset(),
    TaskStatus.FAILED: frozenset(),
    TaskStatus.INTERRUPTED: frozenset(),
}


class InvalidTaskStateTransition(ValueError):
    def __init__(self, current: TaskStatus, target: TaskStatus) -> None:
        self.current = current
        self.target = target
        super().__init__(f"Task cannot transition from {current.value} to {target.value}.")


def can_transition(current: TaskStatus, target: TaskStatus) -> bool:
    return target in ALLOWED_TASK_TRANSITIONS[current]


def ensure_transition(current: TaskStatus, target: TaskStatus) -> None:
    if not can_transition(current, target):
        raise InvalidTaskStateTransition(current, target)
