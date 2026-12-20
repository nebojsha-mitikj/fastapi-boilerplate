from fastapi import FastAPI
from starlette.types import ASGIApp

from app.core.config import Settings
from app.exceptions.handlers import register_exception_handlers
from app.middleware.request_id import RequestIdMiddleware
from app.routers.health import router as health_router
from app.routers.v1.router import router as v1_router


class Application(FastAPI):
    def build_middleware_stack(self) -> ASGIApp:
        # Wrap the server error handler too, so 500 responses keep the request ID.
        return RequestIdMiddleware(super().build_middleware_stack())


def create_app(settings: Settings) -> FastAPI:
    application = Application(
        title=settings.app_name,
        debug=settings.app_debug and (settings.is_local or settings.is_testing),
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
    )

    register_exception_handlers(application)
    application.include_router(health_router)
    application.include_router(v1_router, prefix=settings.api_v1_prefix)

    return application
