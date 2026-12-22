from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import paginate
from app.enums.sort_direction import SortDirection
from app.enums.task_status import TaskStatus
from app.models import Task
from app.schemas.task import TaskCreate, TaskQuery, TaskUpdate


class TaskRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def has_tasks(self, project_id: int) -> bool:
        exists = select(Task.id).where(Task.project_id == project_id).exists()
        return bool(await self.session.scalar(select(exists)))

    async def get_by_id(
        self, project_id: int, task_id: int, *, lock: bool = False
    ) -> Task | None:
        query = select(Task).where(Task.project_id == project_id, Task.id == task_id)
        if lock:
            query = query.with_for_update()
        return await self.session.scalar(query)

    async def list_page(
        self, project_id: int, task_query: TaskQuery
    ) -> tuple[list[Task], int]:
        query = select(Task).where(Task.project_id == project_id)
        if task_query.status is not None:
            query = query.where(Task.status == task_query.status)
        if task_query.priority is not None:
            query = query.where(Task.priority == task_query.priority)

        column = Task.title if task_query.sort_by == "title" else Task.created_at
        order = (
            column.desc()
            if task_query.sort_direction == SortDirection.DESC
            else column.asc()
        )
        return await paginate(self.session, query.order_by(order, Task.id), task_query)

    async def create(
        self,
        project_id: int,
        task_create_data: TaskCreate,
        *,
        status: TaskStatus = TaskStatus.TODO,
    ) -> Task:
        task = Task(
            status=status,
            project_id=project_id,
            title=task_create_data.title,
            description=task_create_data.description,
            priority=task_create_data.priority,
        )
        self.session.add(task)
        await self.session.flush()
        return task

    async def update(self, task: Task, task_update_data: TaskUpdate) -> Task:
        task.title = task_update_data.title
        task.description = task_update_data.description
        task.priority = task_update_data.priority
        task.status = task_update_data.status
        await self.session.flush()
        return task

    async def delete(self, task: Task) -> None:
        await self.session.delete(task)
