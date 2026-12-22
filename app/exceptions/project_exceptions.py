from app.exceptions.base import ConflictError, ResourceNotFoundError


class ProjectNotFoundError(ResourceNotFoundError):
    code = "PROJECT_NOT_FOUND"
    public_message = "Project not found."


class ProjectNotEmptyError(ConflictError):
    code = "PROJECT_NOT_EMPTY"
    public_message = "Delete the project's tasks first."
