import pytest
from dishka.integrations.fastapi import FromDishka, inject
from fastapi import FastAPI
from httpx2 import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.exceptions.base import ConflictError

pytestmark = pytest.mark.anyio


@pytest.fixture(autouse=True)
async def seed_probe(db_session: AsyncSession) -> None:
    # Reusing this name catches any table that survived a previous test.
    async with db_session.begin():
        await db_session.execute(text("CREATE TABLE tx_probe (value integer)"))
        await db_session.execute(text("INSERT INTO tx_probe VALUES (1)"))


@pytest.mark.parametrize("value", [10, 20])
async def test_request_commits_are_isolated(
    db_app: FastAPI,
    db_client: AsyncClient,
    db_session: AsyncSession,
    db_engine: AsyncEngine,
    value: int,
) -> None:
    @db_app.post("/probe/{number}")
    @inject
    async def write(number: int, session: FromDishka[AsyncSession]) -> None:
        await session.execute(text("INSERT INTO tx_probe VALUES (:n)"), {"n": number})
        await session.commit()

    @db_app.get("/probe")
    @inject
    async def read(session: FromDishka[AsyncSession]) -> list[int]:
        return list(
            await session.scalars(text("SELECT value FROM tx_probe ORDER BY value"))
        )

    assert (await db_client.post(f"/probe/{value}")).status_code == 200
    assert (await db_client.get("/probe")).json() == [1, value]
    assert await db_session.scalar(text("SELECT max(value) FROM tx_probe")) == value

    async with db_engine.connect() as observer:
        assert await observer.scalar(text("SELECT to_regclass('tx_probe')")) is None


async def test_session_rollback_preserves_previous_commit(
    db_session: AsyncSession,
) -> None:
    await db_session.execute(text("INSERT INTO tx_probe VALUES (2)"))
    await db_session.rollback()

    assert list(await db_session.scalars(text("SELECT value FROM tx_probe"))) == [1]


async def test_failed_request_rolls_back_only_its_writes(
    db_app: FastAPI, db_client: AsyncClient, db_session: AsyncSession
) -> None:
    @db_app.post("/conflict")
    @inject
    async def conflict(session: FromDishka[AsyncSession]) -> None:
        async with session.begin():
            await session.execute(text("INSERT INTO tx_probe VALUES (2)"))
            raise ConflictError()

    assert (await db_client.post("/conflict")).status_code == 409
    assert list(await db_session.scalars(text("SELECT value FROM tx_probe"))) == [1]


async def test_request_cleanup_discards_uncommitted_writes(
    db_app: FastAPI, db_client: AsyncClient, db_session: AsyncSession
) -> None:
    @db_app.post("/uncommitted")
    @inject
    async def uncommitted(session: FromDishka[AsyncSession]) -> None:
        await session.execute(text("INSERT INTO tx_probe VALUES (2)"))

    assert (await db_client.post("/uncommitted")).status_code == 200
    assert list(await db_session.scalars(text("SELECT value FROM tx_probe"))) == [1]
