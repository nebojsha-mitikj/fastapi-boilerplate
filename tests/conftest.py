import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import AnyHttpUrl

from app.core.config import Settings
from app.core.factory import create_app
from app.enums.environment import Environment


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    for key in list(os.environ):
        if key.lower() in Settings.model_fields:
            monkeypatch.delenv(key)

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
