# Collection endpoint conventions

Use page-based offset pagination for ordinary list endpoints. Resource
routers define the permitted filters and sort fields; there is no global
filter language or arbitrary SQL column selection.

## Request parameters

| Parameter | Default | Constraint |
| --- | --- | --- |
| page | 1 | 1–1,000,000 |
| per_page | 20 | 1–100 |
| sort_by | Resource-specific | Explicitly allowed fields |
| sort_direction | asc | asc or desc |
| Filters | Resource-specific | Typed and explicitly allowed |

Extend `PaginationParams` with resource-specific query fields and declare
one model as `Annotated[ResourceQuery, Query()]`. Unknown query
parameters, invalid filters and invalid sort fields return the existing
422 error envelope. Every list endpoint documents its own filter options.

For example, a future users endpoint might accept:

```http
GET /api/v1/users?page=2&per_page=20&is_active=true&sort_by=created_at&sort_direction=desc
```

## Response contract

Return `Page[YourResponseSchema]` from paginated collection endpoints.

```json
{
  "data": [
    {"id": 21, "name": "Example"}
  ],
  "meta": {
    "page": 2,
    "per_page": 20,
    "total": 21,
    "total_pages": 2
  }
}
```

- `total` counts all matching items after filters and authorization,
  before pagination.
- `total_pages` is the ceiling of total divided by per_page, or zero
  when no items match.
- Empty collections and pages past the end return HTTP 200 with an
  empty data list and the corresponding metadata.
- Keep the existing error envelope for failures. Do not wrap individual
  resource responses in a collection envelope.

## SQLAlchemy usage

`app.core.pagination.paginate` executes a count and a bounded page query
on the supplied request session. It returns the selected scalar items and
their total; the caller converts items to public response schemas.

The supplied statement must be an **unpaginated, deterministically
ordered select with exactly one SQL row per item**. Apply authorization
and filters before pagination. Do not pass a statement that already has
limit/offset or collection joins that multiply rows; construct a suitable
one-row-per-item query first. Use SQLAlchemy expressions and bound
parameters, not interpolated SQL.

A hypothetical users router could use the following pattern. The User
model and UserResponse schema are examples only, not part of the
boilerplate.

```python
from typing import Annotated, Literal

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import paginate
from app.enums.sort_direction import SortDirection
from app.models.user import User
from app.routers.responses import VALIDATION_RESPONSE
from app.schemas.pagination import Page, PaginationParams


class UserQuery(PaginationParams):
    is_active: bool | None = None
    sort_by: Literal["id", "created_at"] = "id"
    sort_direction: SortDirection = SortDirection.ASC


class UserResponse(BaseModel):
    id: int
    name: str


router = APIRouter(prefix="/users", tags=["Users"], route_class=DishkaRoute)


@router.get("", responses=VALIDATION_RESPONSE)
async def list_users(
    params: Annotated[UserQuery, Query()],
    session: FromDishka[AsyncSession],
) -> Page[UserResponse]:
    statement = select(User)
    # Apply any required access restrictions before filtering.
    if params.is_active is not None:
        statement = statement.where(User.is_active == params.is_active)

    allowed_columns = {"id": User.id, "created_at": User.created_at}
    column = allowed_columns[params.sort_by]
    ordering = (
        column.desc() if params.sort_direction == SortDirection.DESC else column.asc()
    )
    statement = statement.order_by(ordering)
    if params.sort_by != "id":
        statement = statement.order_by(User.id.asc())

    users, total = await paginate(session, statement, params)
    items = [UserResponse.model_validate(user, from_attributes=True) for user in users]
    return Page[UserResponse].from_items(items, total, params)
```

Register the resource router in `app/routers/v1/router.py`.
For complex queries, move the query into the resource repository and
keep business rules in the service.

A unique tie-breaker makes the ordering deterministic for equal sort
values. Offset pagination can still shift when records change between
requests; a count and page query are separate statements, not a
guaranteed snapshot. Exact counts and deep offsets can be expensive.
Introduce cursor pagination only where a concrete resource needs it.

## Operational endpoints

- `GET /health`: liveness only; HTTP 200 with {"status":"ok"}.
- `GET /ready`: attempts SELECT 1 on the request's database session.
  HTTP 200 with {"status":"ready"} when successful, or HTTP 503 with
  the standard SERVICE_UNAVAILABLE error envelope on database failure
  or a query timeout. No connection details are exposed.

The readiness query has a two-second application timeout (including
connection acquisition; cancellation and session cleanup may add time).
Use readiness for traffic routing when PostgreSQL is required, not to
restart the API merely because the database is unavailable. Readiness
does not check schema compatibility or downstream integrations.

Keep the production Docker health check on /health. The isolated image
smoke test intentionally runs without a database. If successful readiness
probes create too much request-log traffic, include /ready in
LOG_REQUESTS_EXCLUDE_PATHS; excluded failures will also be omitted from
the request log, so monitor the probe's status separately.
