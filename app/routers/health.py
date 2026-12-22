import asyncio

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.routers.responses import SERVICE_UNAVAILABLE_RESPONSE, Responses

router = APIRouter(tags=["Health"], route_class=DishkaRoute)

READINESS_TIMEOUT_SECONDS = 2
READINESS_RESPONSES: Responses = {
    503: {**SERVICE_UNAVAILABLE_RESPONSE[503], "description": "Database unavailable"},
}


@router.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready", responses=READINESS_RESPONSES)
async def readiness_check(session: FromDishka[AsyncSession]) -> dict[str, str]:
    try:
        async with asyncio.timeout(READINESS_TIMEOUT_SECONDS):
            await session.execute(text("SELECT 1"))
    except (SQLAlchemyError, TimeoutError) as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE) from exc

    return {"status": "ready"}
