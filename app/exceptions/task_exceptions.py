from app.exceptions.base import ConflictError, ResourceNotFoundError


class TaskNotFoundError(ResourceNotFoundError):
    code = "TASK_NOT_FOUND"
    public_message = "Task not found."


class InvalidStatusTransitionError(ConflictError):
    code = "INVALID_STATUS_TRANSITION"
    public_message = "Tasks must pass through in_progress between todo and done."
