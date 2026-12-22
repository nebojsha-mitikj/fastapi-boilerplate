import pytest

from app.enums.task_status import TaskStatus
from app.exceptions.task_exceptions import InvalidStatusTransitionError
from app.services.task_service import validate_transition


@pytest.mark.parametrize("current", list(TaskStatus))
@pytest.mark.parametrize("target", list(TaskStatus))
def test_status_transitions(current: TaskStatus, target: TaskStatus) -> None:
    if current == target or TaskStatus.IN_PROGRESS in (current, target):
        validate_transition(current, target)
    else:
        with pytest.raises(InvalidStatusTransitionError):
            validate_transition(current, target)
