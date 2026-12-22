from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.enums.sort_direction import SortDirection
from app.enums.task_priority import TaskPriority
from app.enums.task_status import TaskStatus
from app.schemas.pagination import PaginationParams

TaskTitle = Annotated[str, Field(min_length=1, max_length=160)]
TaskDescription = Annotated[str | None, Field(max_length=2000)]


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: TaskTitle
    description: TaskDescription = None
    priority: TaskPriority = TaskPriority.NORMAL


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: TaskTitle
    description: TaskDescription
    priority: TaskPriority
    status: TaskStatus


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    title: str
    description: str | None
    priority: TaskPriority
    status: TaskStatus
    created_at: datetime
    updated_at: datetime


class TaskQuery(PaginationParams):
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    sort_by: Literal["created_at", "title"] = "created_at"
    sort_direction: SortDirection = SortDirection.DESC
