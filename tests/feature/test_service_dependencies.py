from dishka.integrations.fastapi import FromDishka, inject
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.factory import create_app
from app.services.project_service import ProjectService
from app.services.task_service import TaskService


def test_services_share_one_session_per_request(settings: Settings) -> None:
    app = create_app(settings)
    seen: list[TaskService] = []

    @app.get("/probe")
    @inject
    async def probe(
        project_service: FromDishka[ProjectService],
        task_service: FromDishka[TaskService],
    ) -> None:
        assert task_service.project_service is project_service
        assert task_service.task_repository is project_service.task_repository
        assert task_service.session is project_service.session
        assert task_service.session is project_service.project_repository.session
        assert task_service.session is task_service.task_repository.session
        seen.append(task_service)

    with TestClient(app) as client:
        assert client.get("/probe").status_code == 200
        assert client.get("/probe").status_code == 200

    assert seen[0] is not seen[1]
    assert seen[0].session is not seen[1].session
    assert seen[0].task_repository is not seen[1].task_repository
