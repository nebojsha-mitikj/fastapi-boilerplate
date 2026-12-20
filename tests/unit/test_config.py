from pathlib import Path

import pytest
from pydantic import AnyHttpUrl, ValidationError

from app.core.config import Settings
from app.enums.environment import Environment
from app.enums.log_level import LogLevel


def test_default_settings(settings: Settings) -> None:
    assert settings.app_name == "FastAPI Boilerplate"
    assert settings.app_debug is False
    assert settings.app_timezone == "UTC"
    assert settings.api_v1_prefix == "/api/v1"
    assert settings.log_level == LogLevel.INFO
    assert settings.log_file_enabled is False
    assert settings.log_file_rotation == "00:00"


@pytest.mark.parametrize(
    ("field", "config"),
    [
        ("app_env", {"app_url": "http://testserver"}),
        ("app_url", {"app_env": "testing"}),
    ],
)
def test_required_settings(
    clean_environment: None,
    field: str,
    config: dict[str, str],
) -> None:
    with pytest.raises(ValidationError) as exc_info:
        # noinspection PyArgumentList
        Settings(_env_file=None, **config)

    assert any(
        error["loc"] == (field,) and error["type"] == "missing"
        for error in exc_info.value.errors()
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("app_env", "invalid"),
        ("app_url", "invalid-url"),
        ("app_url", "ftp://example.com"),
        ("log_level", "INVALID"),
    ],
)
def test_invalid_settings_are_rejected(
    clean_environment: None,
    field: str,
    value: str,
) -> None:
    config = {
        "app_env": "testing",
        "app_url": "http://testserver",
        field: value,
    }

    with pytest.raises(ValidationError) as exc_info:
        # noinspection PyArgumentList
        Settings(_env_file=None, **config)

    assert any(error["loc"] == (field,) for error in exc_info.value.errors())


@pytest.mark.parametrize(
    ("environment", "is_local", "is_testing", "is_staging", "is_production"),
    [
        (Environment.LOCAL, True, False, False, False),
        (Environment.TESTING, False, True, False, False),
        (Environment.STAGING, False, False, True, False),
        (Environment.PRODUCTION, False, False, False, True),
    ],
)
def test_environment_helpers(
    clean_environment: None,
    environment: Environment,
    is_local: bool,
    is_testing: bool,
    is_staging: bool,
    is_production: bool,
) -> None:
    # noinspection PyArgumentList
    settings = Settings(
        _env_file=None,
        app_env=environment,
        app_url=AnyHttpUrl("http://testserver"),
    )

    assert settings.is_local is is_local
    assert settings.is_testing is is_testing
    assert settings.is_staging is is_staging
    assert settings.is_production is is_production


def test_settings_are_immutable(settings: Settings) -> None:
    with pytest.raises(ValidationError) as exc_info:
        settings.app_debug = True

    assert exc_info.value.errors()[0]["type"] == "frozen_instance"


def test_environment_variables_override_env_file(
    clean_environment: None,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    env_file = tmp_path / ".env"

    env_file.write_text(
        "APP_ENV=local\nAPP_URL=http://localhost:8000\nLOG_LEVEL=DEBUG\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")

    # noinspection PyArgumentList
    settings = Settings(_env_file=env_file)

    assert settings.app_env == Environment.PRODUCTION
    assert settings.log_level == LogLevel.WARNING
    assert settings.app_url == AnyHttpUrl("http://localhost:8000")


def test_env_example_is_valid(
    clean_environment: None,
    pytestconfig: pytest.Config,
) -> None:
    env_file = pytestconfig.rootpath / ".env.example"

    assert env_file.is_file()

    # noinspection PyArgumentList
    settings = Settings(_env_file=env_file)

    assert settings.app_env == Environment.LOCAL
    assert settings.app_name == "FastAPI Boilerplate"
    assert settings.app_url == AnyHttpUrl("http://localhost:8000")
    assert settings.log_file_enabled is False
    assert settings.log_file_rotation == "00:00"
    assert settings.log_file_retention == "7 days"
