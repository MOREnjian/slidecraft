import pytest

from slidecraft_backend.domain.enums import (
    ALLOWED_TASK_TRANSITIONS,
    TERMINAL_TASK_STATUSES,
    InvalidTaskStateTransition,
    TaskStatus,
    can_transition,
    ensure_transition,
)

VALID_TRANSITIONS = [
    (TaskStatus.QUEUED, TaskStatus.ANALYZING),
    (TaskStatus.ANALYZING, TaskStatus.AWAITING_OUTLINE_CONFIRMATION),
    (TaskStatus.ANALYZING, TaskStatus.FAILED),
    (TaskStatus.ANALYZING, TaskStatus.INTERRUPTED),
    (TaskStatus.AWAITING_OUTLINE_CONFIRMATION, TaskStatus.GENERATING),
    (TaskStatus.AWAITING_OUTLINE_CONFIRMATION, TaskStatus.FAILED),
    (TaskStatus.GENERATING, TaskStatus.VALIDATING),
    (TaskStatus.GENERATING, TaskStatus.FAILED),
    (TaskStatus.GENERATING, TaskStatus.INTERRUPTED),
    (TaskStatus.VALIDATING, TaskStatus.EXPORTING),
    (TaskStatus.VALIDATING, TaskStatus.FAILED),
    (TaskStatus.VALIDATING, TaskStatus.INTERRUPTED),
    (TaskStatus.EXPORTING, TaskStatus.COMPLETED),
    (TaskStatus.EXPORTING, TaskStatus.FAILED),
    (TaskStatus.EXPORTING, TaskStatus.INTERRUPTED),
]


@pytest.mark.parametrize(("current", "target"), VALID_TRANSITIONS)
def test_allowed_transition(current: TaskStatus, target: TaskStatus) -> None:
    assert can_transition(current, target)
    ensure_transition(current, target)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (TaskStatus.QUEUED, TaskStatus.COMPLETED),
        (TaskStatus.QUEUED, TaskStatus.QUEUED),
        (TaskStatus.ANALYZING, TaskStatus.GENERATING),
        (TaskStatus.AWAITING_OUTLINE_CONFIRMATION, TaskStatus.EXPORTING),
        (TaskStatus.GENERATING, TaskStatus.COMPLETED),
        (TaskStatus.VALIDATING, TaskStatus.GENERATING),
        (TaskStatus.EXPORTING, TaskStatus.AWAITING_OUTLINE_CONFIRMATION),
        (TaskStatus.COMPLETED, TaskStatus.GENERATING),
        (TaskStatus.FAILED, TaskStatus.ANALYZING),
        (TaskStatus.INTERRUPTED, TaskStatus.QUEUED),
    ],
)
def test_illegal_transition_is_rejected(
    current: TaskStatus,
    target: TaskStatus,
) -> None:
    assert not can_transition(current, target)
    with pytest.raises(InvalidTaskStateTransition) as exc_info:
        ensure_transition(current, target)

    assert exc_info.value.current is current
    assert exc_info.value.target is target


def test_terminal_statuses_have_no_outgoing_transitions() -> None:
    for status in TERMINAL_TASK_STATUSES:
        assert ALLOWED_TASK_TRANSITIONS[status] == frozenset()
