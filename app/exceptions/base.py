class DomainError(Exception):
    """Only code and public_message are exposed to API clients."""

    code = "DOMAIN_ERROR"
    public_message = "The operation was rejected."


class ResourceNotFoundError(DomainError):
    code = "NOT_FOUND"
    public_message = "Resource not found."


class ConflictError(DomainError):
    code = "CONFLICT"
    public_message = "The operation conflicts with the current state."


class ForbiddenError(DomainError):
    code = "FORBIDDEN"
    public_message = "This operation is not allowed."
