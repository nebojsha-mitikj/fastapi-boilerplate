import socket
from pathlib import Path
from unittest.mock import Mock

import pytest
from sqlalchemy import Connection

from app.enums.environment import Environment
from tests.postgres import isolated_settings, verify_database

RUN_ID = "a" * 32


@pytest.fixture
def run_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("PGHOSTADDR", "PGSERVICE", "PGOPTIONS"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(socket, "if_nameindex", lambda: [(1, "lo")])
    monkeypatch.setenv("TEST_RUN_ID", RUN_ID)
    monkeypatch.setenv("TEST_DB_PASSWORD", "test-only")


def test_refuses_network_access(
    run_environment: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(socket, "if_nameindex", lambda: [(1, "lo"), (2, "eth0")])
    with pytest.raises(RuntimeError, match="network-isolated"):
        isolated_settings()


def test_ignores_application_credentials(
    run_environment: None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "APP_ENV=staging\nDB_HOST=staging.invalid\nDB_PASSWORD=unused\n"
        "LOG_LEVEL=INVALID\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    monkeypatch.setenv("DB_DATABASE", "production")
    monkeypatch.setenv("DB_USERNAME", "admin")
    monkeypatch.setenv("DB_PASSWORD", "unused")
    monkeypatch.setenv("DB_PORT", "9999")

    settings = isolated_settings()

    assert settings.app_env is Environment.TESTING
    assert settings.db_host == f"/tmp/fastapi-pg-{RUN_ID}/socket"
    assert settings.db_port == 5432
    assert settings.db_database == settings.db_username == "fastapi_test"
    assert settings.db_password.get_secret_value() == "test-only"


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("TEST_RUN_ID", ""),
        ("TEST_RUN_ID", "../staging"),
        ("TEST_DB_PASSWORD", ""),
        ("PGHOSTADDR", "192.0.2.1"),
        ("PGSERVICE", "staging"),
        ("PGOPTIONS", "-c search_path=other"),
    ],
)
def test_invalid_test_environment_is_rejected(
    run_environment: None, monkeypatch: pytest.MonkeyPatch, key: str, value: str
) -> None:
    monkeypatch.setenv(key, value)
    with pytest.raises(RuntimeError):
        isolated_settings()


@pytest.mark.parametrize(
    ("index", "value"),
    [
        (0, "staging"),
        (1, "admin"),
        (2, "other"),
        (3, False),
        (4, True),
        (5, True),
        (6, True),
    ],
)
def test_rejects_unexpected_server(
    run_environment: None, index: int, value: object
) -> None:
    row: list[object] = [
        "fastapi_test",
        "fastapi_test",
        f"fastapi_test_{RUN_ID}",
        True,
        False,
        False,
        False,
    ]
    row[index] = value
    connection = Mock(spec=Connection)
    connection.exec_driver_sql.return_value.one.return_value = row

    with pytest.raises(RuntimeError, match="Refusing to migrate"):
        verify_database(connection)
