import json
import sys
from datetime import UTC
from typing import TYPE_CHECKING

from loguru import logger

from app.core.config import Settings

if TYPE_CHECKING:
    from loguru import Message


def configure_logging(settings: Settings) -> None:
    """Replace the process-wide loguru sinks with one JSON stream."""

    def write_json(message: Message) -> None:
        record = message.record
        timestamp = record["time"].astimezone(UTC).isoformat(timespec="milliseconds")

        payload: dict[str, object] = {
            "timestamp": timestamp.replace("+00:00", "Z"),
            "level": record["level"].name,
            "logger": record["name"],
            "message": record["message"],
            "environment": settings.app_env.value,
        }

        if record["extra"]:
            payload["context"] = record["extra"]

        if record["exception"]:
            payload["exception"] = message.rstrip()

        print(
            json.dumps(payload, ensure_ascii=False, default=str),
            file=sys.stdout,
            flush=True,
        )

    logger.remove()

    logger.add(
        write_json,
        level=settings.log_level.value,
        format=lambda _: "{exception}",
        backtrace=False,
        diagnose=False,
    )
