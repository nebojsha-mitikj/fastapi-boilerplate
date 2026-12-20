import json
from collections.abc import Iterator
from datetime import UTC, datetime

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
