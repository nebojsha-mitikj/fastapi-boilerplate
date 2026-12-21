import json
from collections.abc import Iterator
from uuid import UUID

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient
from loguru import logger

from app.core.config import Settings
from app.core.factory import create_app


@pytest.fixture
def logs() -> Iterator[list[str]]:
    lines: list[str] = []
    sink = logger.add(
        lines.append,
        serialize=True,
        filter="app.middleware.request_logging",
    )
    try:
        yield lines
    finally:
        logger.remove(sink)


@pytest.fixture
def api(settings: Settings) -> Iterator[TestClient]:
    app = create_app(settings.model_copy(update={"log_requests_enabled": True}))
    router = APIRouter()

    @router.get("/items/{item_id}")
    async def item(item_id: int) -> int:
        if item_id == 0:
            raise RuntimeError("test failure")
        return item_id

    app.include_router(router, prefix="/api/v1")
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


@pytest.mark.parametrize(
    ("path", "status", "level", "template"),
    [
        ("/api/v1/items/123", 200, "INFO", "/api/v1/items/{item_id}"),
        ("/api/v1/items/invalid", 422, "WARNING", "/api/v1/items/{item_id}"),
        ("/api/v1/items/0", 500, "ERROR", "/api/v1/items/{item_id}"),
        ("/docs", 200, "INFO", "<no-template>"),
        ("/secret", 404, "WARNING", "<unmatched>"),
    ],
)
def test_request_log(
    api: TestClient,
    logs: list[str],
    path: str,
    status: int,
    level: str,
    template: str,
) -> None:
    response = api.get(path + "?token=secret", headers={"Authorization": "secret"})
    assert response.status_code == status
    assert len(logs) == 1
    assert "secret" not in logs[0]
    record = json.loads(logs[0])["record"]
    assert record["level"]["name"] == level
    assert record["message"] == "HTTP request completed"
    context = record["extra"]
    assert context.pop("duration_ms") >= 0
    assert context == {
        "request_id": response.headers["X-Request-ID"],
        "method": "GET",
        "path": template,
        "status_code": status,
    }


def test_slow_request(
    api: TestClient,
    logs: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    times = iter([1.0, 2.0])
    monkeypatch.setattr(
        "app.middleware.request_logging.perf_counter",
        lambda: next(times),
    )
    response = api.get("/api/v1/items/1")
    assert response.status_code == 200
    record = json.loads(logs[0])["record"]
    assert record["level"]["name"] == "WARNING"
    assert record["extra"]["duration_ms"] == 1000


def test_excluded_path(api: TestClient, logs: list[str]) -> None:
    assert api.get("/health").status_code == 200
    assert logs == []


def test_disabled_in_testing(client: TestClient, logs: list[str]) -> None:
    response = client.get("/missing")
    assert UUID(response.headers["X-Request-ID"]).version == 4
    assert logs == []


def test_environment_overrides(
    database_environment: None,
    monkeypatch: pytest.MonkeyPatch,
    logs: list[str],
) -> None:
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("APP_URL", "http://testserver")
    monkeypatch.setenv("LOG_REQUESTS_EXCLUDE_PATHS", '["/skip"]')
    monkeypatch.setenv("LOG_REQUESTS_SLOW_MS", "250")
    # noinspection PyArgumentList
    config = Settings(_env_file=None)
    assert config.log_requests_slow_ms == 250
    with TestClient(create_app(config)) as client:
        client.get("/skip")
        assert logs == []
        client.get("/health")
        assert len(logs) == 1
