from collections.abc import Awaitable, Callable, Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from loguru import logger
from starlette.exceptions import HTTPException

from app.exceptions.base import (
    ConflictError,
    DomainError,
    ForbiddenError,
    ResourceNotFoundError,
)
from app.schemas.error import ErrorResponse

DOMAIN_STATUS = {
    ResourceNotFoundError: 404,
    ForbiddenError: 403,
    ConflictError: 409,
    DomainError: 400,
}

VALIDATION_MESSAGES = {
    "missing": "This field is required.",
    "json_invalid": "Invalid JSON.",
    "int_parsing": "Enter a valid integer.",
    "string_type": "Enter a valid string.",
}


def error_response(
    status_code: int,
    code: str,
    message: str,
    *,
    errors: dict[str, list[str]] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(code=code, message=message, errors=errors)

    return JSONResponse(body.model_dump(exclude_none=True), status_code, headers)


def domain_handler(
    status_code: int,
) -> Callable[[Request, DomainError], Awaitable[JSONResponse]]:
    async def handle(request: Request, exc: DomainError) -> JSONResponse:
        return error_response(status_code, exc.code, exc.public_message)

    return handle


def register_exception_handlers(app: FastAPI) -> None:
    for error_type, status_code in DOMAIN_STATUS.items():
        app.exception_handler(error_type)(domain_handler(status_code))

    @app.exception_handler(RequestValidationError)
    async def validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors: dict[str, list[str]] = {}

        for error in exc.errors():
            location = error["loc"]

            if location and location[0] == "body":
                location = location[1:]

            field = ".".join(map(str, location)) or "body"

            if error["type"] == "json_invalid":
                field = "body"

            message = VALIDATION_MESSAGES.get(error["type"], "Invalid value.")
            errors.setdefault(field, []).append(message)

        return error_response(
            422, "VALIDATION_ERROR", "Validation failed", errors=errors
        )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> Response:
        if exc.status_code < 400:
            return await http_exception_handler(request, exc)

        try:
            status = HTTPStatus(exc.status_code)
        except ValueError:
            return error_response(
                exc.status_code, "HTTP_ERROR", "Request failed", headers=exc.headers
            )

        return error_response(
            status.value, status.name, status.phrase, headers=exc.headers
        )

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.opt(exception=exc).error("Unhandled application error")

        return error_response(500, "INTERNAL_SERVER_ERROR", "Internal server error")
