from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import Settings
from app.core.factory import create_app
from app.dependencies.database import SessionDep


def test_postgres_connection(db_settings: Settings) -> None:
    app = create_app(db_settings)

    @app.get("/probe")
    async def probe(session: SessionDep) -> str:
        result = await session.execute(text("SELECT current_database()"))
        return result.scalar_one()

    with TestClient(app) as client:
        response = client.get("/probe")

    assert response.status_code == 200
    assert response.json() == db_settings.db_database
