from uuid import UUID, uuid4

from fastapi import Request
from fastapi.testclient import TestClient
from loguru import logger

from app.core.config import Settings
from app.core.factory import create_app


def test_request_ids_are_generated_by_the_server(client: TestClient) -> None:
    supplied = str(uuid4())
    first = client.get("/health", headers={"X-Request-ID": supplied})
    second = client.get("/missing")

    assert first.status_code == 200
    assert second.status_code == 404
    ids = [response.headers["X-Request-ID"] for response in (first, second)]
    assert all(UUID(value).version == 4 for value in ids)
    assert len({supplied, *ids}) == 3


def test_request_id_matches_state_and_logs(settings: Settings) -> None:
    app = create_app(settings)

    @app.get("/probe")
    async def probe(request: Request) -> dict[str, str]:
        logger.info("Request probe")
        return {"id": request.state.request_id}

    @app.get("/fail")
    async def fail() -> None:
        raise RuntimeError("Test failure")

    logs: list[str] = []
    sink = logger.add(
        logs.append,
        format="{extra[request_id]} {message}",
        filter=lambda record: (
            record["message"] in {"Request probe", "Unhandled application error"}
        ),
        diagnose=False,
    )
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            success = client.get("/probe")
            failure = client.get("/fail")
    finally:
        logger.remove(sink)

    assert success.status_code == 200
    assert failure.status_code == 500
    success_id = success.headers["X-Request-ID"]
    failure_id = failure.headers["X-Request-ID"]
    assert success.json()["id"] == success_id
    assert success_id != failure_id
    assert [line.splitlines()[0] for line in logs] == [
        f"{success_id} Request probe",
        f"{failure_id} Unhandled application error",
    ]
