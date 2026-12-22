from sqlalchemy.ext.asyncio import AsyncSession

from app.enums.task_priority import TaskPriority
from app.enums.task_status import TaskStatus
from app.repositories.project_repository import ProjectRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.project import ProjectCreate
from app.schemas.task import TaskCreate

DEMO_PROJECT_NAME = "Demo sprint"

# Fixture states are set here only. TaskService still starts every new task in todo.
DEMO_TASKS = (
    (TaskCreate(title="Review the brief"), TaskStatus.DONE),
    (
        TaskCreate(title="Prepare demo", priority=TaskPriority.HIGH),
        TaskStatus.IN_PROGRESS,
    ),
    (TaskCreate(title="Collect feedback"), TaskStatus.TODO),
)


class DemoSeedService:
    def __init__(
        self,
        session: AsyncSession,
        project_repository: ProjectRepository,
        task_repository: TaskRepository,
    ) -> None:
        self.session = session
        self.project_repository = project_repository
        self.task_repository = task_repository

    async def seed(self) -> bool:
        async with self.session.begin():
            if await self.project_repository.exists_by_name(DEMO_PROJECT_NAME):
                return False
            project = await self.project_repository.create(
                ProjectCreate(name=DEMO_PROJECT_NAME)
            )
            for task_create_data, status in DEMO_TASKS:
                await self.task_repository.create(
                    project.id, task_create_data, status=status
                )
        return True
