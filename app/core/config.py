from functools import lru_cache

from pydantic import AnyHttpUrl, Field, PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.enums.environment import Environment
from app.enums.log_level import LogLevel


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        frozen=True,
    )

    # Application
    app_name: str = "FastAPI Boilerplate"
    app_env: Environment
    app_debug: bool = False
    app_url: AnyHttpUrl
    app_timezone: str = "UTC"

    # API
    api_v1_prefix: str = "/api/v1"

    # Logging
    log_level: LogLevel = LogLevel.INFO
    log_file_enabled: bool = False
    log_file_rotation: str = "00:00"
    log_file_retention: str = "7 days"

    # HTTP request logging
    log_requests_enabled: bool = Field(
        default_factory=lambda data: data.get("app_env") != Environment.TESTING
    )
    log_requests_exclude_paths: tuple[str, ...] = ("/health",)
    log_requests_slow_ms: PositiveInt = 1000

    @property
    def is_local(self) -> bool:
        return self.app_env == Environment.LOCAL

    @property
    def is_testing(self) -> bool:
        return self.app_env == Environment.TESTING

    @property
    def is_staging(self) -> bool:
        return self.app_env == Environment.STAGING

    @property
    def is_production(self) -> bool:
        return self.app_env == Environment.PRODUCTION


@lru_cache
def get_settings() -> Settings:
    # noinspection PyArgumentList
    return Settings()
