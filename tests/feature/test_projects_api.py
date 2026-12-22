from datetime import datetime

import pytest
from httpx2 import AsyncClient

pytestmark = pytest.mark.anyio
PROJECTS = "/api/v1/projects"


async def test_project_lifecycle(db_client: AsyncClient) -> None:
    created = await db_client.post(
        PROJECTS, json={"name": "  Sprint  ", "description": "First draft"}
    )
    assert created.status_code == 201
    assert created.json()["name"] == "Sprint"
    assert created.json()["description"] == "First draft"
    assert created.headers["x-request-id"]
    created_at = datetime.fromisoformat(created.json()["created_at"])
    assert created_at.utcoffset() is not None
    assert created.json()["created_at"] == created.json()["updated_at"]
    url = f"{PROJECTS}/{created.json()['id']}"
    assert (await db_client.get(PROJECTS)).json()["data"] == [created.json()]
    # PUT replaces every writable field; null clears the description.
    updated = await db_client.put(url, json={"name": "Launch", "description": None})
    assert updated.status_code == 200
    assert updated.json()["name"] == "Launch"
    assert updated.json()["description"] is None
    assert updated.json()["created_at"] == created.json()["created_at"]
    assert datetime.fromisoformat(updated.json()["updated_at"]) >= created_at
    assert (await db_client.get(url)).json() == updated.json()
    deleted = await db_client.delete(url)
    assert deleted.status_code == 204
    assert deleted.content == b""
    missing = await db_client.get(url)
    assert missing.status_code == 404
    assert missing.json()["code"] == "PROJECT_NOT_FOUND"


async def test_project_pagination_and_not_found(db_client: AsyncClient) -> None:
    first = await db_client.post(PROJECTS, json={"name": "First"})
    second = await db_client.post(PROJECTS, json={"name": "Second"})
    assert first.status_code == second.status_code == 201
    page = await db_client.get(PROJECTS, params={"page": 2, "per_page": 1})
    assert page.status_code == 200
    assert page.json() == {
        "data": [second.json()],
        "meta": {"page": 2, "per_page": 1, "total": 2, "total_pages": 2},
    }
    missing = f"{PROJECTS}/-1"
    updated = await db_client.put(
        missing, json={"name": "Missing", "description": None}
    )
    deleted = await db_client.delete(missing)
    assert updated.status_code == deleted.status_code == 404
    assert updated.json()["code"] == deleted.json()["code"] == "PROJECT_NOT_FOUND"
