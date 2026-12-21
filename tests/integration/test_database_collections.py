import pytest
from httpx2 import AsyncClient
from sqlalchemy import literal, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import paginate
from app.schemas.pagination import Page, PaginationParams

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize(
    ("minimum", "descending", "page", "expected", "total"),
    [
        (1, False, 1, [1, 2], 5),
        (2, True, 2, [3, 2], 4),
        (2, False, 3, [], 4),
        (6, False, 1, [], 0),
    ],
)
async def test_paginate_filtered_ordered_query(
    db_session: AsyncSession,
    minimum: int,
    descending: bool,
    page: int,
    expected: list[int],
    total: int,
) -> None:
    numbers = union_all(
        *(select(literal(number).label("value")) for number in range(1, 6))
    ).subquery()
    value = numbers.c.value
    ordering = value.desc() if descending else value.asc()
    statement = select(value).where(value >= minimum).order_by(ordering)
    params = PaginationParams(page=page, per_page=2)

    items, count = await paginate(db_session, statement, params)
    result = Page[int].from_items(items, count, params)

    assert result.data == expected
    assert result.meta.total == total


async def test_database_readiness(db_client: AsyncClient) -> None:
    response = await db_client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
