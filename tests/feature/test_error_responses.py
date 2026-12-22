from collections.abc import Iterator
from typing import Literal
from uuid import UUID

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import Settings
from app.core.factory import create_app
from app.exceptions.base import (
    ExternalServiceError,
    RateLimitExceededError,
    ServiceUnavailableError,
    UnauthorizedError,
    UnprocessableEntityError,
)
from app.routers.responses import (
    AUTH_RESPONSES,
    BAD_GATEWAY_RESPONSE,
    BAD_REQUEST_RESPONSE,
    CONFLICT_RESPONSE,
    INTERNAL_SERVER_ERROR_RESPONSE,
    NOT_FOUND_RESPONSE,
    RATE_LIMIT_RESPONSE,
    SERVICE_UNAVAILABLE_RESPONSE,
    VALIDATION_RESPONSE,
)


class Probe(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=3, max_length=8)
    count: int = Field(ge=1, le=5)
    enabled: bool
    key: UUID
    choice: Literal["one", "two"]
    labels: list[str]
    metadata: dict[str, str]

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        if value == "hidden":
            raise ValueError("private detail")
        return value


@pytest.fixture
def error_client(settings: Settings) -> Iterator[TestClient]:
    app = create_app(settings)
    router = APIRouter()

    @router.get(
        "/failure/{kind}",
        responses=(
            BAD_REQUEST_RESPONSE
            | AUTH_RESPONSES
            | NOT_FOUND_RESPONSE
            | CONFLICT_RESPONSE
            | VALIDATION_RESPONSE
            | RATE_LIMIT_RESPONSE
            | INTERNAL_SERVER_ERROR_RESPONSE
            | BAD_GATEWAY_RESPONSE
            | SERVICE_UNAVAILABLE_RESPONSE
        ),
    )
    async def failure(kind: str) -> None:
        if kind == "limited":
            raise RateLimitExceededError(retry_after_seconds=30)
        errors = {
            "auth": UnauthorizedError,
            "invalid": UnprocessableEntityError,
            "unknown_delay": RateLimitExceededError,
            "gateway": ExternalServiceError,
            "offline": ServiceUnavailableError,
        }
        raise errors[kind]("private detail")

    @router.post("/validate", responses=VALIDATION_RESPONSE)
    async def validate(body: Probe) -> None:
        pass

    app.include_router(router)
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize(
    ("kind", "status", "code"),
    [
        ("auth", 401, "UNAUTHORIZED"),
        ("invalid", 422, "UNPROCESSABLE_ENTITY"),
        ("limited", 429, "RATE_LIMIT_EXCEEDED"),
        ("unknown_delay", 429, "RATE_LIMIT_EXCEEDED"),
        ("gateway", 502, "BAD_GATEWAY"),
        ("offline", 503, "SERVICE_UNAVAILABLE"),
    ],
)
def test_domain_status_and_headers(
    error_client: TestClient, kind: str, status: int, code: str
) -> None:
    response = error_client.get(f"/failure/{kind}")
    assert response.status_code == status
    assert response.json()["code"] == code
    assert "private detail" not in response.text
    assert response.headers.get("WWW-Authenticate") == (
        "Bearer" if kind == "auth" else None
    )
    assert response.headers.get("Retry-After") == ("30" if kind == "limited" else None)


def test_negative_retry_delay_is_invalid() -> None:
    with pytest.raises(ValueError):
        RateLimitExceededError(retry_after_seconds=-1)


def test_safe_validation_messages(error_client: TestClient) -> None:
    response = error_client.post(
        "/validate",
        json={
            "title": "hidden",
            "count": 0,
            "enabled": "private detail",
            "key": "private detail",
            "choice": "private detail",
            "labels": {},
            "metadata": [],
            "unexpected": "private detail",
        },
    )
    assert response.status_code == 422
    assert response.json()["errors"] == {
        "title": ["Invalid value."],
        "count": ["Value is too small."],
        "enabled": ["Enter a valid boolean."],
        "key": ["Enter a valid UUID."],
        "choice": ["Invalid selection."],
        "labels": ["Enter a valid list."],
        "metadata": ["Enter a valid object."],
        "unexpected": ["Unexpected field."],
    }
    assert "private detail" not in response.text
    assert "hidden" not in response.text


def test_route_specific_openapi_errors(error_client: TestClient) -> None:
    paths = error_client.get("/openapi.json").json()["paths"]
    responses = paths["/failure/{kind}"]["get"]["responses"]
    for status in (
        "400",
        "401",
        "403",
        "404",
        "409",
        "422",
        "429",
        "500",
        "502",
        "503",
    ):
        schema = responses[status]["content"]["application/json"]["schema"]
        assert schema["$ref"] == "#/components/schemas/ErrorResponse"
    assert "WWW-Authenticate" in responses["401"]["headers"]
    assert "Retry-After" in responses["429"]["headers"]
    assert set(paths["/validate"]["post"]["responses"]) == {"200", "422"}
    assert set(paths["/health"]["get"]["responses"]) == {"200"}
    assert set(paths["/ready"]["get"]["responses"]) == {"200", "503"}
