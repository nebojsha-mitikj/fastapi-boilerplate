from collections.abc import Iterator
from typing import Annotated, Literal

import pytest
from fastapi import Query
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.factory import create_app
from app.enums.sort_direction import SortDirection
from app.schemas.pagination import Page, PaginationParams


class ProbeQuery(PaginationParams):
    minimum: int | None = None
    sort_by: Literal["value"] = "value"
    sort_direction: SortDirection = SortDirection.ASC


@pytest.fixture
def collection_client(settings: Settings) -> Iterator[TestClient]:
    app = create_app(settings)

    @app.get("/api/v1/probe")
    async def probe(params: Annotated[ProbeQuery, Query()]) -> Page[int]:
        values = [
            value
            for value in (1, 2, 3, 4)
            if params.minimum is None or value >= params.minimum
        ]
        values.sort(reverse=params.sort_direction == SortDirection.DESC)
        page = values[params.offset : params.offset + params.per_page]
        return Page[int].from_items(page, len(values), params)

    with TestClient(app) as client:
        yield client


def test_collection_contract(collection_client: TestClient) -> None:
    response = collection_client.get(
        "/api/v1/probe?minimum=2&sort_by=value&sort_direction=desc&page=2&per_page=2"
    )

    assert response.status_code == 200
    assert response.json() == {
        "data": [2],
        "meta": {"page": 2, "per_page": 2, "total": 3, "total_pages": 2},
    }


@pytest.mark.parametrize(
    "query",
    [
        "page=0",
        "per_page=101",
        "sort_by=unknown",
        "sort_direction=random",
        "minimum=invalid",
        "unknown=1",
    ],
)
def test_invalid_collection_parameters(
    collection_client: TestClient, query: str
) -> None:
    response = collection_client.get(f"/api/v1/probe?{query}")

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_collection_parameters_are_documented(collection_client: TestClient) -> None:
    schema = collection_client.get("/openapi.json").json()
    operation = schema["paths"]["/api/v1/probe"]["get"]
    assert {parameter["name"] for parameter in operation["parameters"]} == {
        "page",
        "per_page",
        "minimum",
        "sort_by",
        "sort_direction",
    }
