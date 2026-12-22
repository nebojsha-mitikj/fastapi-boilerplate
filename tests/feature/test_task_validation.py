import pytest
from fastapi.testclient import TestClient

TASKS = "/api/v1/projects/1/tasks"


@pytest.mark.parametrize(
    "body",
    [
        {"title": "   "},
        {"title": "a" * 161},
        {"title": "Test", "priority": "urgent"},
        {"title": "Test", "project_id": 5},
        {"title": "Test", "status": "done"},
    ],
)
def test_invalid_task_body(client: TestClient, body: dict[str, object]) -> None:
    response = client.post(TASKS, json=body)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.headers["x-request-id"]


@pytest.mark.parametrize("missing", ["title", "description", "priority", "status"])
def test_task_update_requires_every_writable_field(
    client: TestClient, missing: str
) -> None:
    body: dict[str, object] = {
        "title": "Review",
        "description": None,
        "priority": "high",
        "status": "in_progress",
    }
    del body[missing]
    response = client.put(f"{TASKS}/1", json=body)
    assert response.status_code == 422
    assert response.json()["errors"] == {missing: ["This field is required."]}
