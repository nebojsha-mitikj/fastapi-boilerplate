import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import AnyHttpUrl

from app.core.config import Settings
from app.core.factory import create_app
from app.enums.environment import Environment

pytest_plugins = ("tests.postgres",)


@pytest.fixture
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in list(os.environ):
        if key.lower() in Settings.model_fields:
            monkeypatch.delenv(key)


@pytest.fixture
def database_environment(
    clean_environment: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DB_DATABASE", "fastapi_test")
    monkeypatch.setenv("DB_USERNAME", "test_user")
    monkeypatch.setenv("DB_PASSWORD", "test-only")


@pytest.fixture
def settings(database_environment: None) -> Settings:
    # noinspection PyArgumentList
    return Settings(
        _env_file=None,
        app_env=Environment.TESTING,
        app_url=AnyHttpUrl("http://testserver"),
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    application = create_app(settings)

    with TestClient(application) as test_client:
        yield test_client
