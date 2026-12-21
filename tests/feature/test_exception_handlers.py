import json
from collections.abc import Iterator

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from loguru import logger
from pydantic import BaseModel

from app.core.config import Settings
from app.core.factory import create_app
from app.enums.environment import Environment
from app.exceptions.base import (
    ConflictError,
    DomainError,
    ForbiddenError,
    ResourceNotFoundError,
)


class AlreadyCompleted(ConflictError):
    code = "ALREADY_COMPLETED"
    public_message = "Already completed."


class Item(BaseModel):
    quantity: int


@pytest.fixture
def api(settings: Settings) -> Iterator[TestClient]:
    app = create_app(settings)

    @app.get("/domain/{kind}")
    async def domain(kind: str):
        errors = {
            "missing": ResourceNotFoundError,
            "denied": ForbiddenError,
            "conflict": AlreadyCompleted,
            "other": DomainError,
        }
        raise errors[kind]("private detail")

    @app.post("/items")
    async def items(body: list[Item]):
        return body

    @app.get("/private")
    async def private():
        raise HTTPException(
            401,
            "private detail",
            headers={"WWW-Authenticate": "Bearer"},
        )

    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize(
    ("kind", "status", "code"),
    [
        ("missing", 404, "NOT_FOUND"),
        ("denied", 403, "FORBIDDEN"),
        ("conflict", 409, "ALREADY_COMPLETED"),
        ("other", 400, "DOMAIN_ERROR"),
    ],
)
def test_domain_errors(api: TestClient, kind: str, status: int, code: str) -> None:
    response = api.get(f"/domain/{kind}")

    assert response.status_code == status
    assert response.json()["code"] == code
    assert "private detail" not in response.text

    if kind == "conflict":
        assert response.json()["message"] == "Already completed."


def test_validation(api: TestClient) -> None:
    response = api.post("/items", json=[{}, {"quantity": "private detail"}])

    assert response.status_code == 422
    assert response.json() == {
        "code": "VALIDATION_ERROR",
        "message": "Validation failed",
        "errors": {
            "0.quantity": ["This field is required."],
            "1.quantity": ["Enter a valid integer."],
        },
    }


def test_invalid_json(api: TestClient) -> None:
    response = api.post(
        "/items",
        content="{",
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422
    assert response.json()["errors"] == {"body": ["Invalid JSON."]}


def test_http_headers(api: TestClient) -> None:
    response = api.get("/private")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json() == {"code": "UNAUTHORIZED", "message": "Unauthorized"}


def test_routing_errors(client: TestClient) -> None:
    missing = client.get("/does-not-exist")

    assert missing.status_code == 404
    assert missing.json()["code"] == "NOT_FOUND"

    wrong_method = client.post("/health")

    assert wrong_method.status_code == 405
    assert wrong_method.json()["code"] == "METHOD_NOT_ALLOWED"
    assert "GET" in wrong_method.headers["allow"]


@pytest.mark.parametrize("environment", [Environment.STAGING, Environment.PRODUCTION])
def test_unexpected_error(settings: Settings, environment: Environment) -> None:
    config = settings.model_copy(update={"app_env": environment, "app_debug": True})
    app = create_app(config)

    @app.get("/fail")
    async def fail():
        raise RuntimeError("private detail")

    logs: list[str] = []
    sink = logger.add(logs.append, serialize=True, diagnose=False)

    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.get("/fail")
    finally:
        logger.remove(sink)

    assert response.status_code == 500
    assert response.json() == {
        "code": "INTERNAL_SERVER_ERROR",
        "message": "Internal server error",
    }

    assert any("RuntimeError" in json.loads(line)["text"] for line in logs)
