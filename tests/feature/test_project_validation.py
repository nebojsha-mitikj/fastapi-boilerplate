import pytest
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"name": "   "},
        {"name": "a" * 101},
        {"name": "Sprint", "created_at": "2026-01-01"},
    ],
)
def test_invalid_project_body(client: TestClient, body: dict[str, object]) -> None:
    response = client.post("/api/v1/projects", json=body)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.headers["x-request-id"]


@pytest.mark.parametrize("missing", ["name", "description"])
def test_project_update_requires_every_writable_field(
    client: TestClient, missing: str
) -> None:
    body: dict[str, object] = {"name": "Sprint", "description": None}
    del body[missing]
    response = client.put("/api/v1/projects/1", json=body)
    assert response.status_code == 422
    assert response.json()["errors"] == {missing: ["This field is required."]}


@pytest.mark.parametrize(
    "url",
    [
        "/api/v1/projects/not-an-integer",
        "/api/v1/projects?page=0",
        "/api/v1/projects/1/tasks?priority=urgent",
        "/api/v1/projects/1/tasks?per_page=101",
    ],
)
def test_invalid_path_or_query(client: TestClient, url: str) -> None:
    response = client.get(url)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
