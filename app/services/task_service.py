from sqlalchemy.ext.asyncio import AsyncSession

from app.enums.task_status import TaskStatus
from app.exceptions.task_exceptions import (
    InvalidStatusTransitionError,
    TaskNotFoundError,
)
from app.models import Task
from app.repositories.task_repository import TaskRepository
from app.schemas.task import TaskCreate, TaskQuery, TaskUpdate
from app.services.project_service import ProjectService


def validate_transition(current: TaskStatus, target: TaskStatus) -> None:
    if {current, target} == {TaskStatus.TODO, TaskStatus.DONE}:
        raise InvalidStatusTransitionError


class TaskService:
    def __init__(
        self,
        session: AsyncSession,
        task_repository: TaskRepository,
        project_service: ProjectService,
    ) -> None:
        self.session = session
        self.task_repository = task_repository
        self.project_service = project_service

    async def create(self, project_id: int, task_create_data: TaskCreate) -> Task:
        async with self.session.begin():
            await self.project_service.get(project_id, lock=True)
            return await self.task_repository.create(project_id, task_create_data)

    async def get(self, project_id: int, task_id: int, *, lock: bool = False) -> Task:
        task = await self.task_repository.get_by_id(project_id, task_id, lock=lock)
        if task is None:
            raise TaskNotFoundError
        return task

    async def list_page(
        self, project_id: int, task_query: TaskQuery
    ) -> tuple[list[Task], int]:
        await self.project_service.get(project_id)
        return await self.task_repository.list_page(project_id, task_query)

    async def update(
        self, project_id: int, task_id: int, task_update_data: TaskUpdate
    ) -> Task:
        async with self.session.begin():
            task = await self.get(project_id, task_id, lock=True)
            validate_transition(task.status, task_update_data.status)
            return await self.task_repository.update(task, task_update_data)

    async def delete(self, project_id: int, task_id: int) -> None:
        async with self.session.begin():
            task = await self.get(project_id, task_id, lock=True)
            await self.task_repository.delete(task)
