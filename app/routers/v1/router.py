from typing import Any

from fastapi import APIRouter

from app.schemas.error import ErrorResponse

RESPONSES: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorResponse},
}

router = APIRouter(responses=RESPONSES)
