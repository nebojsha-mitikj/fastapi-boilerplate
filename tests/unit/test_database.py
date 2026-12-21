from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.factory import create_app
from app.dependencies.database import SessionDep


def test_session_is_scoped_to_one_request(settings: Settings) -> None:
    app = create_app(settings)
    sessions: list[AsyncSession] = []

    @app.get("/probe")
    async def probe(first: SessionDep, second: SessionDep) -> bool:
        sessions.append(first)
        return first is second

    with TestClient(app) as client:
        assert client.get("/probe").json() is True
        assert client.get("/probe").json() is True

    assert sessions[0] is not sessions[1]
    assert sessions[0].bind is sessions[1].bind
