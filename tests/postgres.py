import os
import re
import socket
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from asgi_lifespan import LifespanManager
from dishka import Provider, Scope
from fastapi import FastAPI
from httpx2 import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.factory import create_app
from app.enums.environment import Environment


def isolated_settings() -> Settings:
    run_id = os.getenv("TEST_RUN_ID", "")
    password = os.getenv("TEST_DB_PASSWORD", "")
    if not re.fullmatch(r"[0-9a-f]{32}", run_id) or not password:
        raise RuntimeError("Start the database with bash scripts/test-postgres.sh")
    if any(os.getenv(key) for key in ("PGHOSTADDR", "PGSERVICE", "PGOPTIONS")):
        raise RuntimeError("Unexpected PostgreSQL connection overrides")
    if {name for _, name in socket.if_nameindex()} != {"lo"}:
        raise RuntimeError("PostgreSQL tests require a network-isolated container")

    # noinspection PyArgumentList
    return Settings(
        _env_file=None,
        app_env=Environment.TESTING,
        app_url=AnyHttpUrl("http://testserver"),
        app_debug=False,
        log_requests_enabled=False,
        db_host=f"/tmp/fastapi-pg-{run_id}/socket",
        db_port=5432,
        db_database="fastapi_test",
        db_username="fastapi_test",
        db_password=SecretStr(password),
    )


@pytest.fixture(scope="session")
def db_settings() -> Settings:
    if os.getenv("RUN_POSTGRES_TESTS") != "1":
        pytest.skip("Run bash scripts/test-postgres.sh for PostgreSQL tests")
    return isolated_settings()


def verify_database(connection: Connection) -> None:
    row = connection.exec_driver_sql(
        """
        SELECT current_database(), current_user, current_setting('cluster_name'),
               inet_server_addr() IS NULL, rolsuper, rolcreatedb, rolcreaterole
        FROM pg_roles WHERE rolname = current_user
        """
    ).one()
    cluster = f"fastapi_test_{os.environ['TEST_RUN_ID']}"
    if tuple(row) != (
        "fastapi_test",
        "fastapi_test",
        cluster,
        True,
        False,
        False,
        False,
    ):
        raise RuntimeError("Refusing to migrate an unexpected PostgreSQL database")


def migrate(connection: Connection) -> None:
    with connection.begin():
        verify_database(connection)

    config = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    config.attributes["connection"] = connection
    command.upgrade(config, "head")
    command.check(config)


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="session")
async def db_engine(
    db_settings: Settings, anyio_backend: str
) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(
        db_settings.database_url, poolclass=NullPool, hide_parameters=True
    )
    try:
        async with engine.connect() as connection:
            await connection.run_sync(migrate)
        yield engine
    finally:
        await engine.dispose()


@pytest.fixture
async def db_sessions(
    db_engine: AsyncEngine,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    async with db_engine.connect() as connection:
        transaction = await connection.begin()
        try:
            yield async_sessionmaker(
                connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            )
        finally:
            if not transaction.is_active:
                pytest.fail("The test ended its outer database transaction")
            await transaction.rollback()


@pytest.fixture
async def db_session(
    db_sessions: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    async with db_sessions() as session:
        yield session


def session_factory_provider(
    sessions: async_sessionmaker[AsyncSession],
) -> Provider:
    """Route a container's sessions through the test's savepoint factory."""

    def session_factory_override() -> async_sessionmaker[AsyncSession]:
        return sessions

    provider = Provider()
    provider.provide(session_factory_override, scope=Scope.APP, override=True)
    return provider


@pytest.fixture
def db_app(
    db_settings: Settings,
    db_sessions: async_sessionmaker[AsyncSession],
) -> FastAPI:
    return create_app(db_settings, providers=(session_factory_provider(db_sessions),))


@pytest.fixture
async def db_client(db_app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with LifespanManager(db_app) as manager:
        transport = ASGITransport(app=manager.app)
        async with AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as client:
            yield client
