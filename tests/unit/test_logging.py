import json
import os
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from loguru import logger

from app.core.config import Settings
from app.core.logging import configure_logging
from app.enums.environment import Environment
from app.enums.log_level import LogLevel


@pytest.fixture(autouse=True)
def reset_logging(settings: Settings) -> Iterator[None]:
    yield
    configure_logging(settings)


@pytest.mark.parametrize("environment", list(Environment))
def test_json_logs(
    settings: Settings,
    environment: Environment,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(settings.model_copy(update={"app_env": environment}))

    logger.warning("Retry {}\nqueued", "Å")

    captured = capsys.readouterr()

    assert captured.err == ""
    assert len(captured.out.splitlines()) == 1

    entry = json.loads(captured.out)

    assert datetime.fromisoformat(entry["timestamp"]).tzinfo == UTC
    assert entry["environment"] == environment.value
    assert entry["level"] == "WARNING"
    assert entry["logger"] == __name__
    assert entry["message"] == "Retry Å\nqueued"
    assert "exception" not in entry


@pytest.mark.parametrize("level", list(LogLevel))
def test_log_threshold(
    settings: Settings,
    level: LogLevel,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(settings.model_copy(update={"log_level": level}))

    for severity in LogLevel:
        logger.log(severity.value, "Threshold check")

    emitted = [
        json.loads(line)["level"] for line in capsys.readouterr().out.splitlines()
    ]

    assert emitted == [
        item.value
        for item in LogLevel
        if logger.level(item.value).no >= logger.level(level.value).no
    ]


def test_exception_includes_traceback(
    settings: Settings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(settings.model_copy(update={"app_env": Environment.PRODUCTION}))

    try:
        raise ValueError("Invalid test input")
    except ValueError:
        logger.exception("Processing failed")

    lines = capsys.readouterr().out.splitlines()

    assert len(lines) == 1

    entry = json.loads(lines[0])

    assert entry["message"] == "Processing failed"
    assert "Traceback" in entry["exception"]
    assert "ValueError: Invalid test input" in entry["exception"]


def test_reconfiguration_does_not_duplicate_logs(
    settings: Settings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(settings)
    configure_logging(settings.model_copy(update={"app_env": Environment.STAGING}))

    logger.info("Ready")

    entry = json.loads(capsys.readouterr().out)

    assert entry["message"] == "Ready"
    assert entry["environment"] == Environment.STAGING.value


def test_bound_context_is_scoped(
    settings: Settings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(settings)

    logger.bind(request_id="abc", attempt=2).info("Retry")
    logger.info("Ready")

    first, second = map(json.loads, capsys.readouterr().out.splitlines())

    assert first["context"] == {"request_id": "abc", "attempt": 2}
    assert "context" not in second


@pytest.mark.parametrize(
    ("environment", "enabled"),
    [
        (Environment.LOCAL, False),
        (Environment.TESTING, True),
        (Environment.STAGING, True),
        (Environment.PRODUCTION, True),
    ],
)
def test_stdout_only(
    settings: Settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    environment: Environment,
    enabled: bool,
) -> None:
    monkeypatch.chdir(tmp_path)

    configure_logging(
        settings.model_copy(
            update={"app_env": environment, "log_file_enabled": enabled},
        ),
    )

    logger.info("Ready")

    assert json.loads(capsys.readouterr().out)["message"] == "Ready"
    assert not (tmp_path / "storage").exists()


def test_local_file_matches_stdout(
    settings: Settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)

    local = settings.model_copy(
        update={"app_env": Environment.LOCAL, "log_file_enabled": True},
    )

    configure_logging(local)
    configure_logging(local)

    logger.debug("Filtered")
    logger.bind(attempt=2).info("Å\n{example}")

    try:
        raise ValueError("Bad input")
    except ValueError:
        logger.exception("Failed")

    path = tmp_path / "storage/logs" / f"app-{date.today()}.log"
    data = path.read_text(encoding="utf-8")

    assert data == capsys.readouterr().out

    first, second = map(json.loads, data.splitlines())

    assert first["context"] == {"attempt": 2}
    assert first["message"] == "Å\n{example}"
    assert "ValueError: Bad input" in second["exception"]


def test_local_rotation_and_retention(
    settings: Settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)

    directory = tmp_path / "storage/logs"
    directory.mkdir(parents=True)

    old = directory / "app-2000-01-01.log"
    old.write_text("expired", encoding="utf-8")
    os.utime(old, (946684800, 946684800))

    configure_logging(
        settings.model_copy(
            update={
                "app_env": Environment.LOCAL,
                "log_file_enabled": True,
                "log_file_rotation": "1 KB",
                "log_file_retention": "7 days",
            },
        ),
    )

    logger.info("x" * 800)
    logger.info("y" * 800)

    assert not old.exists()

    active = directory / f"app-{date.today()}.log"
    archives = [path for path in directory.glob("app-*.log") if path != active]

    assert len(archives) == 1
    assert json.loads(archives[0].read_text(encoding="utf-8"))["message"] == "x" * 800
    assert json.loads(active.read_text(encoding="utf-8"))["message"] == "y" * 800
