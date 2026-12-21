from functools import lru_cache

from pydantic import AnyHttpUrl, Field, PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

from app.enums.environment import Environment
from app.enums.log_level import LogLevel


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,
    )

    # Application
    app_name: str = "FastAPI Boilerplate"
    app_env: Environment
    app_debug: bool = False
    app_url: AnyHttpUrl
    app_timezone: str = "UTC"

    # API
    api_v1_prefix: str = "/api/v1"

    # PostgreSQL
    db_host: str = Field(default="127.0.0.1", min_length=1)
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_database: str = Field(min_length=1)
    db_username: str = Field(min_length=1)
    db_password: SecretStr = Field(min_length=1, repr=False)

    # Logging
    log_level: LogLevel = LogLevel.INFO
    log_file_enabled: bool = False
    log_file_rotation: str = "00:00"
    log_file_retention: str = "7 days"

    # HTTP request logging
    log_requests_enabled: bool = Field(
        default_factory=lambda data: data.get("app_env") != Environment.TESTING,
    )
    log_requests_exclude_paths: tuple[str, ...] = ("/health",)
    log_requests_slow_ms: PositiveInt = 1000

    @property
    def database_url(self) -> URL:
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.db_username,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_database,
        )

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
