import json
import sys
import traceback
from datetime import UTC
from pathlib import Path
from typing import TYPE_CHECKING, cast

from loguru import logger

from app.core.config import Settings

if TYPE_CHECKING:
    from loguru import Record


def configure_logging(settings: Settings) -> None:
    """Emit JSON to stdout and optionally rotate a local development log."""

    def format_json(record: Record) -> str:
        # Both sinks see the same record. Keep internal data out of bound context.
        fields = cast(dict[str, object], record)
        if "_json_line" not in fields:
            timestamp = (
                record["time"].astimezone(UTC).isoformat(timespec="milliseconds")
            )
            payload: dict[str, object] = {
                "timestamp": timestamp.replace("+00:00", "Z"),
                "level": record["level"].name,
                "logger": record["name"],
                "message": record["message"],
                "environment": settings.app_env.value,
            }

            if record["extra"]:
                payload["context"] = record["extra"]

            if exc := record["exception"]:
                payload["exception"] = "".join(
                    traceback.format_exception(*exc),
                ).rstrip()

            fields["_json_line"] = json.dumps(payload, ensure_ascii=False, default=str)

        return "{_json_line}\n"

    logger.remove()
    logger.add(
        sys.stdout,
        level=settings.log_level.value,
        format=format_json,
        backtrace=False,
        diagnose=False,
    )

    if settings.is_local and settings.log_file_enabled:
        logger.add(
            Path("storage/logs/app-{time:YYYY-MM-DD}.log"),
            level=settings.log_level.value,
            format=format_json,
            backtrace=False,
            diagnose=False,
            rotation=settings.log_file_rotation,
            retention=settings.log_file_retention,
            encoding="utf-8",
        )
