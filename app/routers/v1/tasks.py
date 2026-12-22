from typing import Annotated

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Query, status

from app.routers.responses import (
    CONFLICT_RESPONSE,
    NOT_FOUND_RESPONSE,
    VALIDATION_RESPONSE,
)
from app.schemas.pagination import Page
from app.schemas.task import TaskCreate, TaskQuery, TaskResponse, TaskUpdate
from app.services.task_service import TaskService

router = APIRouter(
    prefix="/projects/{project_id}/tasks",
    tags=["Tasks"],
    route_class=DishkaRoute,
    responses=NOT_FOUND_RESPONSE | VALIDATION_RESPONSE,
)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_task(
    project_id: int,
    task_create_data: TaskCreate,
    task_service: FromDishka[TaskService],
) -> TaskResponse:
    task = await task_service.create(project_id, task_create_data)
    return TaskResponse.model_validate(task)


@router.get("")
async def list_tasks(
    project_id: int,
    task_query: Annotated[TaskQuery, Query()],
    task_service: FromDishka[TaskService],
) -> Page[TaskResponse]:
    tasks, total = await task_service.list_page(project_id, task_query)
    return Page[TaskResponse].from_items(
        [TaskResponse.model_validate(task) for task in tasks],
        total,
        task_query,
    )


@router.get("/{task_id}")
async def get_task(
    project_id: int, task_id: int, task_service: FromDishka[TaskService]
) -> TaskResponse:
    task = await task_service.get(project_id, task_id)
    return TaskResponse.model_validate(task)


@router.put("/{task_id}", responses=CONFLICT_RESPONSE)
async def update_task(
    project_id: int,
    task_id: int,
    task_update_data: TaskUpdate,
    task_service: FromDishka[TaskService],
) -> TaskResponse:
    task = await task_service.update(project_id, task_id, task_update_data)
    return TaskResponse.model_validate(task)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    project_id: int, task_id: int, task_service: FromDishka[TaskService]
) -> None:
    await task_service.delete(project_id, task_id)
