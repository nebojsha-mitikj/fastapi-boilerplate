"""OpenAPI metadata. Combine applicable responses with | at the route declaration."""

from typing import Any

from app.schemas.error import ErrorResponse

type Responses = dict[int | str, dict[str, Any]]

BAD_REQUEST_RESPONSE: Responses = {400: {"model": ErrorResponse}}
UNAUTHORIZED_RESPONSE: Responses = {
    401: {
        "model": ErrorResponse,
        "headers": {
            "WWW-Authenticate": {
                "description": "Authentication challenge",
                "schema": {"type": "string"},
            }
        },
    }
}
FORBIDDEN_RESPONSE: Responses = {403: {"model": ErrorResponse}}
NOT_FOUND_RESPONSE: Responses = {404: {"model": ErrorResponse}}
CONFLICT_RESPONSE: Responses = {409: {"model": ErrorResponse}}
VALIDATION_RESPONSE: Responses = {422: {"model": ErrorResponse}}
RATE_LIMIT_RESPONSE: Responses = {
    429: {
        "model": ErrorResponse,
        "headers": {
            "Retry-After": {
                "description": "Seconds to wait before retrying, when known",
                "schema": {"type": "integer", "minimum": 0},
            }
        },
    }
}
INTERNAL_SERVER_ERROR_RESPONSE: Responses = {500: {"model": ErrorResponse}}
BAD_GATEWAY_RESPONSE: Responses = {502: {"model": ErrorResponse}}
SERVICE_UNAVAILABLE_RESPONSE: Responses = {503: {"model": ErrorResponse}}

AUTH_RESPONSES: Responses = UNAUTHORIZED_RESPONSE | FORBIDDEN_RESPONSE
