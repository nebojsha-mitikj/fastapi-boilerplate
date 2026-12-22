from datetime import UTC, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.models.mixins import TimestampMixin


class ProbeBase(DeclarativeBase):
    """Keep the test table out of Alembic's application metadata."""


class TimestampProbe(TimestampMixin, ProbeBase):
    __tablename__ = "timestamp_probe"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]


@pytest.mark.anyio
async def test_timestamp_defaults_and_update(db_session: AsyncSession) -> None:
    connection = await db_session.connection()
    await connection.run_sync(ProbeBase.metadata.create_all)
    item = TimestampProbe(name="Initial")
    db_session.add(item)
    await db_session.flush()
    await db_session.refresh(item)
    created = item.created_at
    assert created.utcoffset() is not None
    assert item.updated_at == created

    # PostgreSQL now() is constant inside our test transaction.
    previous = datetime(2000, 1, 1, tzinfo=UTC)
    item.updated_at = previous
    await db_session.flush()
    item.name = "Edited"
    await db_session.flush()
    await db_session.refresh(item)
    assert item.created_at == created
    assert item.updated_at > previous
    assert item.updated_at.utcoffset() is not None
