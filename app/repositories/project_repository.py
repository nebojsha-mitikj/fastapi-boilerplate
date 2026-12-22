from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import paginate
from app.models import Project
from app.schemas.pagination import PaginationParams
from app.schemas.project import ProjectCreate, ProjectUpdate


class ProjectRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, project_id: int, *, lock: bool = False) -> Project | None:
        return await self.session.get(Project, project_id, with_for_update=lock)

    async def list_page(
        self, pagination_params: PaginationParams
    ) -> tuple[list[Project], int]:
        return await paginate(
            self.session, select(Project).order_by(Project.id), pagination_params
        )

    async def exists_by_name(self, name: str) -> bool:
        return (
            await self.session.scalar(select(Project.id).where(Project.name == name))
            is not None
        )

    async def create(self, project_create_data: ProjectCreate) -> Project:
        project = Project(
            name=project_create_data.name, description=project_create_data.description
        )
        self.session.add(project)
        await self.session.flush()
        return project

    async def update(
        self, project: Project, project_update_data: ProjectUpdate
    ) -> Project:
        project.name = project_update_data.name
        project.description = project_update_data.description
        await self.session.flush()
        return project

    async def delete(self, project: Project) -> None:
        await self.session.delete(project)
