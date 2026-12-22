from fastapi.testclient import TestClient


def test_crud_documents_only_applicable_responses(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    projects = "/api/v1/projects"
    project = f"{projects}/{{project_id}}"
    tasks = f"{project}/tasks"
    task = f"{tasks}/{{task_id}}"
    expected = {
        (projects, "post"): {"201", "422"},
        (projects, "get"): {"200", "422"},
        (project, "get"): {"200", "404", "422"},
        (project, "put"): {"200", "404", "422"},
        (project, "delete"): {"204", "404", "409", "422"},
        (tasks, "post"): {"201", "404", "422"},
        (tasks, "get"): {"200", "404", "422"},
        (task, "get"): {"200", "404", "422"},
        (task, "put"): {"200", "404", "409", "422"},
        (task, "delete"): {"204", "404", "422"},
    }
    for (path, method), codes in expected.items():
        responses = paths[path][method]["responses"]
        assert set(responses) == codes, (method, path)
        for code in codes & {"404", "409", "422"}:
            assert responses[code]["content"]["application/json"]["schema"] == {
                "$ref": "#/components/schemas/ErrorResponse"
            }
        if "204" in responses:
            assert "content" not in responses["204"]


def test_write_schemas_require_fields_by_method(client: TestClient) -> None:
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    assert schemas["ProjectCreate"]["required"] == ["name"]
    assert schemas["ProjectUpdate"]["required"] == ["name", "description"]
    assert schemas["TaskCreate"]["required"] == ["title"]
    assert schemas["TaskUpdate"]["required"] == [
        "title",
        "description",
        "priority",
        "status",
    ]
