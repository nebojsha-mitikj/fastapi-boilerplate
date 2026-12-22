from typing import Annotated

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Query, status

from app.routers.responses import (
    CONFLICT_RESPONSE,
    NOT_FOUND_RESPONSE,
    VALIDATION_RESPONSE,
)
from app.schemas.pagination import Page, PaginationParams
from app.schemas.project import ProjectCreate, ProjectResponse, ProjectUpdate
from app.services.project_service import ProjectService

router = APIRouter(
    prefix="/projects",
    tags=["Projects"],
    route_class=DishkaRoute,
    responses=VALIDATION_RESPONSE,
)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_project(
    project_create_data: ProjectCreate,
    project_service: FromDishka[ProjectService],
) -> ProjectResponse:
    project = await project_service.create(project_create_data)
    return ProjectResponse.model_validate(project)


@router.get("")
async def list_projects(
    pagination_params: Annotated[PaginationParams, Query()],
    project_service: FromDishka[ProjectService],
) -> Page[ProjectResponse]:
    projects, total = await project_service.list_page(pagination_params)
    return Page[ProjectResponse].from_items(
        [ProjectResponse.model_validate(project) for project in projects],
        total,
        pagination_params,
    )


@router.get("/{project_id}", responses=NOT_FOUND_RESPONSE)
async def get_project(
    project_id: int, project_service: FromDishka[ProjectService]
) -> ProjectResponse:
    project = await project_service.get(project_id)
    return ProjectResponse.model_validate(project)


@router.put("/{project_id}", responses=NOT_FOUND_RESPONSE)
async def update_project(
    project_id: int,
    project_update_data: ProjectUpdate,
    project_service: FromDishka[ProjectService],
) -> ProjectResponse:
    project = await project_service.update(project_id, project_update_data)
    return ProjectResponse.model_validate(project)


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND_RESPONSE | CONFLICT_RESPONSE,
)
async def delete_project(
    project_id: int, project_service: FromDishka[ProjectService]
) -> None:
    await project_service.delete(project_id)
