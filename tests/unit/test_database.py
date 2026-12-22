import pytest
from dishka import Provider, Scope
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.config import Settings
from app.core.factory import create_app
from app.exceptions.base import ConflictError
from app.routers.responses import VALIDATION_RESPONSE


class ProbeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session


class ProbeService:
    def __init__(self, session: AsyncSession, repository: ProbeRepository) -> None:
        self.session = session
        self.repository = repository


def test_request_dependencies_and_cleanup(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    sessions: list[AsyncSession] = []
    closed_sessions: list[AsyncSession] = []
    disposed_engines: list[AsyncEngine] = []
    services: list[ProbeService] = []
    close = AsyncSession.close
    dispose = AsyncEngine.dispose

    async def track_close(session: AsyncSession) -> None:
        await close(session)
        closed_sessions.append(session)

    async def track_dispose(engine: AsyncEngine, close: bool = True) -> None:
        await dispose(engine, close=close)
        disposed_engines.append(engine)

    monkeypatch.setattr(AsyncSession, "close", track_close)
    monkeypatch.setattr(AsyncEngine, "dispose", track_dispose)

    provider = Provider()
    provider.provide_all(ProbeRepository, ProbeService, scope=Scope.REQUEST)
    app = create_app(settings, providers=(provider,))
    router = APIRouter(route_class=DishkaRoute)

    @router.get("/probe/{fail}", responses=VALIDATION_RESPONSE)
    async def probe(
        fail: bool,
        service: FromDishka[ProbeService],
        session: FromDishka[AsyncSession],
        injected_settings: FromDishka[Settings],
    ) -> bool:
        sessions.append(session)
        services.append(service)
        assert injected_settings is settings
        assert service.session is service.repository.session is session
        if fail:
            raise ConflictError()
        return True

    app.include_router(router)

    with TestClient(app) as client:
        schema = client.get("/openapi.json").json()["paths"]["/probe/{fail}"]["get"]
        assert [item["name"] for item in schema["parameters"]] == ["fail"]
        assert client.get("/probe/invalid").status_code == 422
        assert not sessions
        assert client.get("/probe/false").json() is True
        assert client.get("/probe/true").status_code == 409
        assert closed_sessions == sessions
        assert not disposed_engines
        assert sessions[0] is not sessions[1]
        assert sessions[0].bind is sessions[1].bind
        assert services[0] is not services[1]
        assert services[0].repository is not services[1].repository

    assert disposed_engines == [sessions[0].bind]


def test_health_does_not_create_database_engine(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unexpected_engine(*args: object, **kwargs: object) -> None:
        pytest.fail("Liveness must not initialize the database engine")

    monkeypatch.setattr("app.core.database.create_async_engine", unexpected_engine)

    with TestClient(create_app(settings)) as client:
        assert client.get("/health").status_code == 200


def test_each_application_owns_its_container(settings: Settings) -> None:
    router = APIRouter(route_class=DishkaRoute)

    @router.get("/settings")
    async def probe(injected_settings: FromDishka[Settings]) -> str:
        return injected_settings.app_name

    first = create_app(settings)
    second = create_app(settings.model_copy(update={"app_name": "Other app"}))
    first.include_router(router)
    second.include_router(router)
    with TestClient(first) as first_client, TestClient(second) as second_client:
        assert first_client.get("/settings").json() == settings.app_name
        assert second_client.get("/settings").json() == "Other app"
