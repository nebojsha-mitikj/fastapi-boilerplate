from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.pagination import PaginationParams


async def paginate[T](
    session: AsyncSession,
    statement: Select[T],
    params: PaginationParams,
) -> tuple[list[T], int]:
    """Paginate an ordered, unpaginated select with one SQL row per item."""
    count = select(func.count()).select_from(statement.order_by(None).subquery())
    total = (await session.execute(count)).scalar_one()
    items = await session.scalars(
        statement.limit(params.per_page).offset(params.offset)
    )
    return list(items), total
