import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.factory import create_app
from app.enums.environment import Environment


@pytest.mark.parametrize(
    ("environment", "expected_status"),
    [
        (Environment.LOCAL, status.HTTP_200_OK),
        (Environment.TESTING, status.HTTP_200_OK),
        (Environment.STAGING, status.HTTP_200_OK),
        (Environment.PRODUCTION, status.HTTP_404_NOT_FOUND),
    ],
)
@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_documentation_access(
    settings: Settings,
    environment: Environment,
    expected_status: int,
    path: str,
) -> None:
    config = settings.model_copy(update={"app_env": environment})

    with TestClient(create_app(config)) as client:
        response = client.get(path, follow_redirects=False)

    assert response.status_code == expected_status


def test_health_is_available_in_production(settings: Settings) -> None:
    config = settings.model_copy(
        update={"app_env": Environment.PRODUCTION},
    )

    with TestClient(create_app(config)) as client:
        response = client.get("/health", follow_redirects=False)

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "ok"}
