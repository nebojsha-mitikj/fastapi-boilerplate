from datetime import datetime

import pytest
from httpx2 import AsyncClient

pytestmark = pytest.mark.anyio
PROJECTS = "/api/v1/projects"


async def test_task_lifecycle_and_conflicts(db_client: AsyncClient) -> None:
    project = await db_client.post(PROJECTS, json={"name": "Sprint"})
    url = f"{PROJECTS}/{project.json()['id']}"
    created = await db_client.post(
        f"{url}/tasks", json={"title": "Review", "description": "Read it twice"}
    )
    assert created.status_code == 201
    assert created.json()["status"] == "todo"
    assert created.json()["description"] == "Read it twice"
    assert created.json()["priority"] == "normal"
    assert created.json()["created_at"] == created.json()["updated_at"]
    created_at = datetime.fromisoformat(created.json()["created_at"])
    assert created_at.utcoffset() is not None
    task = f"{url}/tasks/{created.json()['id']}"
    blocked = await db_client.delete(url)
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "PROJECT_NOT_EMPTY"
    invalid = await db_client.put(
        task,
        json={
            "title": "Changed",
            "description": None,
            "priority": "normal",
            "status": "done",
        },
    )
    assert invalid.status_code == 409
    assert invalid.json()["code"] == "INVALID_STATUS_TRANSITION"
    assert (await db_client.get(task)).json() == created.json()
    for status in ("in_progress", "done"):
        # PUT replaces every writable field; null clears the description.
        updated = await db_client.put(
            task,
            json={
                "title": "Reviewed",
                "description": None,
                "priority": "high",
                "status": status,
            },
        )
        assert updated.status_code == 200
        assert updated.json()["status"] == status
        assert updated.json()["priority"] == "high"
        assert updated.json()["description"] is None
        assert updated.json()["created_at"] == created.json()["created_at"]
        assert datetime.fromisoformat(updated.json()["updated_at"]) >= created_at
        assert (await db_client.get(task)).json() == updated.json()
    deleted = await db_client.delete(task)
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert (await db_client.get(task)).json()["code"] == "TASK_NOT_FOUND"
    assert (await db_client.delete(url)).status_code == 204


async def test_parent_scope_and_filtering(db_client: AsyncClient) -> None:
    one = await db_client.post(PROJECTS, json={"name": "One"})
    two = await db_client.post(PROJECTS, json={"name": "Two"})
    url = f"{PROJECTS}/{one.json()['id']}/tasks"
    other = f"{PROJECTS}/{two.json()['id']}/tasks"
    for title in ("Bravo", "Alpha"):
        await db_client.post(url, json={"title": title, "priority": "high"})
    await db_client.post(url, json={"title": "Normal"})
    page = await db_client.get(
        f"{url}?priority=high&status=todo&sort_by=title&sort_direction=asc&per_page=1"
    )
    assert page.json()["meta"]["total"] == 2
    item = page.json()["data"][0]
    assert item["title"] == "Alpha"
    assert (await db_client.get(other)).json()["data"] == []
    wrong_parent = f"{other}/{item['id']}"
    assert (await db_client.get(wrong_parent)).json()["code"] == "TASK_NOT_FOUND"
    assert (await db_client.delete(wrong_parent)).status_code == 404
    assert (await db_client.get(f"{url}/{item['id']}")).status_code == 200
    assert (await db_client.get(f"{url}?sort_by=unknown")).status_code == 422


async def test_create_task_requires_existing_project(db_client: AsyncClient) -> None:
    response = await db_client.post(
        f"{PROJECTS}/999999/tasks", json={"title": "Review"}
    )
    assert response.status_code == 404
    assert response.json()["code"] == "PROJECT_NOT_FOUND"
    missing_collection = await db_client.get(f"{PROJECTS}/999999/tasks")
    assert missing_collection.status_code == 404
    assert missing_collection.json()["code"] == "PROJECT_NOT_FOUND"


async def test_task_cannot_be_updated_from_another_project(
    db_client: AsyncClient,
) -> None:
    owner = await db_client.post(PROJECTS, json={"name": "Owner"})
    other = await db_client.post(PROJECTS, json={"name": "Other"})
    tasks = f"{PROJECTS}/{owner.json()['id']}/tasks"
    created = await db_client.post(tasks, json={"title": "Original"})
    task_id = created.json()["id"]
    response = await db_client.put(
        f"{PROJECTS}/{other.json()['id']}/tasks/{task_id}",
        json={
            "title": "Changed",
            "description": None,
            "priority": "normal",
            "status": "in_progress",
        },
    )
    assert response.status_code == 404
    assert (await db_client.get(f"{tasks}/{task_id}")).json() == created.json()
