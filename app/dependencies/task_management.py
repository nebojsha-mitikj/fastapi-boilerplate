from dishka import Provider, Scope, provide_all

from app.repositories.project_repository import ProjectRepository
from app.repositories.task_repository import TaskRepository
from app.services.demo_seed_service import DemoSeedService
from app.services.project_service import ProjectService
from app.services.task_service import TaskService


class TaskManagementProvider(Provider):
    scope = Scope.REQUEST
    repositories = provide_all(ProjectRepository, TaskRepository)
    services = provide_all(ProjectService, TaskService, DemoSeedService)
