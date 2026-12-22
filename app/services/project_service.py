from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions.project_exceptions import ProjectNotEmptyError, ProjectNotFoundError
from app.models import Project
from app.repositories.project_repository import ProjectRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.pagination import PaginationParams
from app.schemas.project import ProjectCreate, ProjectUpdate


class ProjectService:
    def __init__(
        self,
        session: AsyncSession,
        project_repository: ProjectRepository,
        task_repository: TaskRepository,
    ) -> None:
        self.session = session
        self.project_repository = project_repository
        self.task_repository = task_repository

    async def get(self, project_id: int, *, lock: bool = False) -> Project:
        project = await self.project_repository.get_by_id(project_id, lock=lock)
        if project is None:
            raise ProjectNotFoundError
        return project

    async def list_page(
        self, pagination_params: PaginationParams
    ) -> tuple[list[Project], int]:
        return await self.project_repository.list_page(pagination_params)

    async def create(self, project_create_data: ProjectCreate) -> Project:
        async with self.session.begin():
            return await self.project_repository.create(project_create_data)

    async def update(
        self, project_id: int, project_update_data: ProjectUpdate
    ) -> Project:
        async with self.session.begin():
            project = await self.get(project_id, lock=True)
            return await self.project_repository.update(project, project_update_data)

    async def delete(self, project_id: int) -> None:
        async with self.session.begin():
            # Lock the parent before checking for children so a concurrent insert waits.
            project = await self.get(project_id, lock=True)
            if await self.task_repository.has_tasks(project_id):
                raise ProjectNotEmptyError
            await self.project_repository.delete(project)
