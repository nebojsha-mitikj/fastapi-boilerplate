from time import perf_counter

from loguru import logger
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import Settings
from app.enums.log_level import LogLevel


def route_template(scope: Scope) -> str:
    # Included FastAPI routers can store the full prefix separately.
    route = scope.get("fastapi", {}).get("effective_route_context")
    route = route or scope.get("route")
    template = getattr(route, "path_format", None)
    if template:
        return template
    return "<no-template>" if "endpoint" in scope else "<unmatched>"


class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.excluded_paths = settings.log_requests_exclude_paths
        self.slow_ms = settings.log_requests_slow_ms

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in self.excluded_paths:
            await self.app(scope, receive, send)
            return

        start = perf_counter()
        status: int | None = None
        finished: float | None = None

        async def track_response(message: Message) -> None:
            nonlocal status, finished
            await send(message)
            if message["type"] == "http.response.start":
                status = message["status"]
            elif message["type"] == "http.response.body" and not message.get(
                "more_body"
            ):
                finished = perf_counter()

        try:
            await self.app(scope, receive, track_response)
        finally:
            end = finished if finished is not None else perf_counter()
            duration_ms = (end - start) * 1000
            if status is None or status >= 500:
                level = LogLevel.ERROR
            elif finished is None or status >= 400 or duration_ms >= self.slow_ms:
                level = LogLevel.WARNING
            else:
                level = LogLevel.INFO

            logger.bind(
                method=scope["method"],
                path=route_template(scope),
                status_code=status,
                duration_ms=round(duration_ms, 2),
            ).log(
                level.value,
                "HTTP request completed"
                if finished is not None
                else "HTTP request incomplete",
            )
