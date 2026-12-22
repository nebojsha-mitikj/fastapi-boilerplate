from datetime import UTC, datetime

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.commands.seed_projects import run
from app.core.config import Settings
from app.enums.task_priority import TaskPriority
from app.enums.task_status import TaskStatus
from app.models import Project, Task
from app.repositories.project_repository import ProjectRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.project import ProjectCreate, ProjectUpdate
from app.schemas.task import TaskCreate, TaskQuery, TaskUpdate
from tests.factories.projects import build_project
from tests.factories.tasks import build_task
from tests.postgres import session_factory_provider

pytestmark = pytest.mark.anyio


async def test_seed_command_runs_in_a_request_scope(
    db_settings: Settings,
    db_sessions: async_sessionmaker[AsyncSession],
    db_session: AsyncSession,
) -> None:
    provider = session_factory_provider(db_sessions)
    assert await run(db_settings, provider)
    assert not await run(db_settings, provider)
    statuses = await db_session.scalars(select(Task.status).order_by(Task.id))
    assert list(statuses) == [TaskStatus.DONE, TaskStatus.IN_PROGRESS, TaskStatus.TODO]


async def test_task_enums_store_values_with_named_checks(
    db_session: AsyncSession,
) -> None:
    task = build_task(
        build_project(), status=TaskStatus.IN_PROGRESS, priority=TaskPriority.HIGH
    )
    db_session.add(task)
    await db_session.flush()
    stored = await db_session.execute(
        text("SELECT status, priority FROM tasks WHERE id = :id"), {"id": task.id}
    )
    assert tuple(stored.one()) == ("in_progress", "high")
    checks = await db_session.scalars(
        text(
            "SELECT conname FROM pg_constraint "
            "WHERE conrelid = 'tasks'::regclass AND contype = 'c'"
        )
    )
    assert set(checks) == {"ck_tasks_status", "ck_tasks_priority"}
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            await db_session.execute(
                text("UPDATE tasks SET status = 'IN_PROGRESS' WHERE id = :id"),
                {"id": task.id},
            )


async def test_foreign_key_failure_rolls_back_both_writes(
    db_session: AsyncSession,
) -> None:
    with pytest.raises(IntegrityError):
        async with db_session.begin():
            await ProjectRepository(db_session).create(ProjectCreate(name="Rollback"))
            await TaskRepository(db_session).create(-1, TaskCreate(title="Orphan"))
    assert await db_session.scalar(select(Project.id)) is None


async def test_task_page_breaks_ties_by_id(db_session: AsyncSession) -> None:
    project = build_project()
    first = build_task(project)
    second = build_task(project)
    db_session.add_all([first, second, build_task(build_project("Other"))])
    await db_session.flush()
    items, total = await TaskRepository(db_session).list_page(
        project.id, TaskQuery(page=2, per_page=1)
    )
    assert total == 2
    assert items == [second]


async def test_repository_updates_fetch_timestamps(db_session: AsyncSession) -> None:
    project_repository = ProjectRepository(db_session)
    task_repository = TaskRepository(db_session)
    project = await project_repository.create(ProjectCreate(name="Initial"))
    task = await task_repository.create(project.id, TaskCreate(title="Initial"))
    project_created_at = project.created_at
    task_created_at = task.created_at

    # now() is constant inside the test's outer PostgreSQL transaction.
    previous = datetime(2000, 1, 1, tzinfo=UTC)
    project.updated_at = previous
    task.updated_at = previous
    await db_session.flush()

    await project_repository.update(
        project, ProjectUpdate(name="Edited", description=None)
    )
    await task_repository.update(
        task,
        TaskUpdate(
            title="Edited",
            description=None,
            priority=TaskPriority.NORMAL,
            status=TaskStatus.IN_PROGRESS,
        ),
    )

    # The mixin retrieves both updates during flush without session.refresh().
    assert project.created_at == project_created_at
    assert task.created_at == task_created_at
    assert project.updated_at == project_created_at > previous
    assert task.updated_at == task_created_at > previous
