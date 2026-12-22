import asyncio
from collections.abc import AsyncIterator
from unittest.mock import AsyncMock

import pytest
from dishka import Provider, Scope
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.factory import create_app
from app.routers import health


def test_readiness_is_ready(settings: Settings) -> None:
    session = AsyncMock(spec=AsyncSession)

    async def override() -> AsyncIterator[AsyncSession]:
        yield session

    provider = Provider()
    provider.provide(override, scope=Scope.REQUEST, override=True)
    app = create_app(settings, providers=(provider,))

    with TestClient(app) as client:
        response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
    assert response.headers["X-Request-ID"]
    session.execute.assert_awaited_once()
    assert str(session.execute.call_args.args[0]) == "SELECT 1"


@pytest.mark.parametrize("failure", ["database", "timeout"])
def test_readiness_unavailable(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    session = AsyncMock(spec=AsyncSession)

    if failure == "database":
        session.execute.side_effect = SQLAlchemyError("private database detail")
    else:

        async def slow_query(*args: object, **kwargs: object) -> None:
            await asyncio.sleep(1)

        monkeypatch.setattr(health, "READINESS_TIMEOUT_SECONDS", 0.01)
        session.execute.side_effect = slow_query

    async def override() -> AsyncIterator[AsyncSession]:
        yield session

    provider = Provider()
    provider.provide(override, scope=Scope.REQUEST, override=True)
    app = create_app(settings, providers=(provider,))

    with TestClient(app) as client:
        response = client.get("/ready")
        liveness = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {
        "code": "SERVICE_UNAVAILABLE",
        "message": "Service Unavailable",
    }
    assert response.headers["X-Request-ID"]
    assert liveness.status_code == 200
    assert liveness.json() == {"status": "ok"}
    session.execute.assert_awaited_once()


def test_readiness_error_schema(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()

    assert "503" in schema["paths"]["/ready"]["get"]["responses"]
