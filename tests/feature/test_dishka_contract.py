from typing import Annotated, get_args, get_origin, get_type_hints

from dishka import FromComponent
from dishka.integrations.fastapi import DishkaRoute, FromDishka, inject
from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute, iter_route_contexts
from pydantic import BaseModel

from app.core.config import Settings
from app.core.factory import create_app


def unresolved_dishka_parameters(app: FastAPI) -> list[str]:
    """Report endpoint parameters that were not processed by Dishka."""
    invalid = []
    marker_type = type(FromComponent())
    # FastAPI includes routers lazily; resolve their effective route contexts.
    for route in iter_route_contexts(app.routes):
        if not isinstance(route.original_route, APIRoute) or route.endpoint is None:
            continue
        for name, annotation in get_type_hints(
            route.endpoint, include_extras=True
        ).items():
            if name == "return" or get_origin(annotation) is not Annotated:
                continue
            if any(
                isinstance(marker, marker_type) for marker in get_args(annotation)[1:]
            ):
                for method in sorted(route.methods or ()):
                    invalid.append(f"{method} {route.path}: {name}")
    return invalid


def test_application_dishka_contract(settings: Settings) -> None:
    invalid = unresolved_dishka_parameters(create_app(settings))
    assert not invalid, (
        f"Use DishkaRoute or @inject for these unresolved dependencies: {invalid}"
    )


class ProbeDependency(BaseModel):
    value: int


def test_contract_detects_missing_dishka_injection() -> None:
    app = FastAPI()
    parent = APIRouter(prefix="/api/v1")
    regular = APIRouter(prefix="/probes")
    injected = APIRouter(prefix="/probes", route_class=DishkaRoute)

    @regular.post("/missing")
    async def missing(dependency: FromDishka[ProbeDependency]) -> int:
        return dependency.value

    @regular.post("/hidden", include_in_schema=False)
    async def hidden(dependency: FromDishka[ProbeDependency]) -> int:
        return dependency.value

    @regular.post("/explicit")
    @inject
    async def explicit(dependency: FromDishka[ProbeDependency]) -> int:
        return dependency.value

    @regular.post("/plain")
    async def plain(payload: ProbeDependency) -> int:
        return payload.value

    @injected.post("/automatic")
    async def automatic(dependency: FromDishka[ProbeDependency]) -> int:
        return dependency.value

    parent.include_router(regular)
    parent.include_router(injected)
    app.include_router(parent)

    assert unresolved_dishka_parameters(app) == [
        "POST /api/v1/probes/missing: dependency",
        "POST /api/v1/probes/hidden: dependency",
    ]
