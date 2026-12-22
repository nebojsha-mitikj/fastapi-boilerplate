from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from dishka import Provider
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from starlette.types import ASGIApp

from app.core.config import Settings
from app.dependencies.container import create_container
from app.exceptions.handlers import register_exception_handlers
from app.middleware.request_id import RequestIdMiddleware
from app.middleware.request_logging import RequestLoggingMiddleware
from app.routers.health import router as health_router
from app.routers.v1.router import router as v1_router


class Application(FastAPI):
    def __init__(self, settings: Settings, providers: tuple[Provider, ...]) -> None:
        super().__init__(
            title=settings.app_name,
            lifespan=self._lifespan,
            debug=settings.app_debug and (settings.is_local or settings.is_testing),
            docs_url=None if settings.is_production else "/docs",
            redoc_url=None if settings.is_production else "/redoc",
            openapi_url=None if settings.is_production else "/openapi.json",
        )
        self.settings = settings
        self.container = create_container(settings, *providers)
        setup_dishka(self.container, self)

    @asynccontextmanager
    async def _lifespan(self, _app: FastAPI) -> AsyncGenerator[None]:
        try:
            yield
        finally:
            await self.container.close()

    def build_middleware_stack(self) -> ASGIApp:
        # Keep both wrappers outside the server error handler for 500 responses.
        stack = super().build_middleware_stack()
        if self.settings.log_requests_enabled:
            stack = RequestLoggingMiddleware(stack, self.settings)
        return RequestIdMiddleware(stack)


def create_app(settings: Settings, *, providers: tuple[Provider, ...] = ()) -> FastAPI:
    application = Application(settings, providers)
    register_exception_handlers(application)
    application.include_router(health_router)
    application.include_router(v1_router, prefix=settings.api_v1_prefix)

    return application
