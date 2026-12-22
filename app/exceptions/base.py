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


class UnauthorizedError(DomainError):
    code = "UNAUTHORIZED"
    public_message = "Authentication is required."


class UnprocessableEntityError(DomainError):
    code = "UNPROCESSABLE_ENTITY"
    public_message = "The request could not be processed."


class RateLimitExceededError(DomainError):
    code = "RATE_LIMIT_EXCEEDED"
    public_message = "Too many requests."

    def __init__(self, *args: object, retry_after_seconds: int | None = None) -> None:
        super().__init__(*args)
        if retry_after_seconds is not None and retry_after_seconds < 0:
            raise ValueError("Retry delay must be non-negative.")
        self.retry_after_seconds = retry_after_seconds


class ExternalServiceError(DomainError):
    code = "BAD_GATEWAY"
    public_message = "An external service returned an invalid response."


class ServiceUnavailableError(DomainError):
    code = "SERVICE_UNAVAILABLE"
    public_message = "The service is temporarily unavailable."
