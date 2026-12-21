import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import Settings
from app.core.factory import create_app
from app.dependencies.database import SessionDep


@pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_TESTS") != "1",
    reason="Set RUN_POSTGRES_TESTS=1 to check local PostgreSQL",
)
def test_postgres_connection() -> None:
    # noinspection PyArgumentList
    settings = Settings()
    assert settings.is_local or settings.is_testing
    app = create_app(settings)

    @app.get("/probe")
    async def probe(session: SessionDep) -> str:
        result = await session.execute(text("SELECT current_database()"))
        return result.scalar_one()

    with TestClient(app) as client:
        response = client.get("/probe")

    assert response.status_code == 200
    assert response.json() == settings.db_database
