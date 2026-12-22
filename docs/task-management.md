# Project and task API example

Use this branch for local development with a separate, disposable database.
These routes have no authentication. Keep the example out of production.
The migration starts at Alembic base and assumes there are no existing revisions.
Revision e101fffbddb2 was rewritten in place to store enum values. If your
`.env.crud` database already applied the earlier version, run
`uv run --locked --env-file .env.crud alembic downgrade -1` and then
`alembic upgrade head` again, or recreate that disposable database.

## Try it

Use a separate Docker Compose project, database and environment file so
switching back to main is safe. Copy `.env.example` to `.env.crud`, set
`APP_ENV=local`, `DB_DATABASE=fastapi_crud`, `DB_PORT=5433` and a new nonempty
`DB_PASSWORD`. Keep `DB_HOST=127.0.0.1` and the port free. Confirm no exported
environment variables redirect these commands to another database.
See [local PostgreSQL setup](local-postgres.md) for password generation.

```bash
uv sync --locked
docker compose --env-file .env.crud -p fastapi-crud-example up -d --wait postgres
uv run --locked --env-file .env.crud alembic upgrade head
uv run --locked --env-file .env.crud alembic check
uv run --locked --env-file .env.crud python -m app.commands.seed_projects
uv run --locked --env-file .env.crud uvicorn app.main:app --reload --no-access-log
```

Open http://127.0.0.1:8000/docs or use the requests below.
The seeder skips the demo project if a project named Demo sprint already exists.
It preserves any edits to that project's tasks. Run the demo seeder sequentially,
not from application startup or concurrent workers.

```bash
api=http://127.0.0.1:8000/api/v1
curl -s "$api/projects"
# Substitute the returned project ID.
project=1
curl -i "$api/projects/$project/tasks" --json '{"title":"Check release","priority":"high"}'
curl -s "$api/projects/$project/tasks?status=todo&priority=high&sort_by=title&sort_direction=asc&page=1&per_page=10"
# Substitute the ID from the create response.
task=4
curl -i -X PUT "$api/projects/$project/tasks/$task" \
  --json '{"title":"Check release","description":null,"priority":"high","status":"in_progress"}'
```

Both collections support GET and POST. Append the item ID for GET, PUT and DELETE.
PUT replaces every writable field, so its body must contain all of them:
`name` and `description` for a project; `title`, `description`, `priority` and
`status` for a task. Omitting any field returns 422, and `"description": null`
clears the description. POST keeps defaults: description is optional and
priority defaults to normal. Tasks start in todo. They can remain in the
same state or move one step in either direction between todo, in_progress
and done. Skipping a step returns 409. A project must be empty before deletion.

## Dependency injection

Start at `app/dependencies/task_management.py`. Its TaskManagementProvider
registers both repositories and both services with `provide_all` at
Scope.REQUEST. It is registered in `app/dependencies/container.py`.

Routers use `APIRouter(route_class=DishkaRoute)` and inject the service by
type, e.g. `task_service: FromDishka[TaskService]`. No manual factory
functions or dependency aliases are necessary.

- ProjectService receives the session, ProjectRepository and TaskRepository.
- TaskService receives the session, TaskRepository and ProjectService.
- Dishka shares the same session and repository instances within a request.
- Constructors are plain Python. Unit tests can pass fakes directly.
- Each write service starts its transaction before the first query.
  TaskService calls ProjectService.get inside that transaction, not another
  write method. Repositories flush but never commit independently.

The seeder shows Dishka outside HTTP. `app/commands/seed_projects.py` has two
parts. `run(settings, *providers)` opens the container and a request scope,
resolves `DemoSeedService` and returns whether it created the demo project.
`main()` refuses to run outside APP_ENV=local, calls `run` and prints the result.
`DemoSeedService` owns the seeding transaction and is the only place that
creates tasks in done or in_progress directly; TaskService keeps starting every
new task in todo. TaskManagementProvider registers it with the other services.

See `tests/feature/test_service_dependencies.py` for session sharing.
The status transition rule stays a pure function and is tested without
a database.

## Follow a request

1. Open `app/routers/v1/tasks.py` and follow `create_task`. The router receives
   the project ID from the URL and a validated `TaskCreate` body. Passing them
   separately prevents callers from overriding the parent in JSON. The existing
   middleware handles request logging and the X-Request-ID response header.
2. In `app/services/task_service.py`, the service starts a transaction before
   reading the project. It calls the project service to check and lock the
   parent. Deleting a project takes the same lock before checking for tasks.
   A failure raises a domain exception and rolls back the transaction.
3. In `app/repositories/task_repository.py`, create adds the task and flushes
   to load its ID and timestamps. Flushing keeps the transaction open. The
   service commits when its context exits successfully. The router serializes
   the resulting model through `TaskResponse`.
4. For an update, the repository fetches the row using both IDs with a lock.
   The service checks the status transition. The repository assigns fields and
   flushes the update. Both models inherit TimestampMixin, which retrieves
   updated_at during flush without a manual refresh. A no-op update may leave
   the timestamp unchanged.
5. For a list, the repository applies filters before counting and paging.
   It uses the task ID to break sort ties. Compare the project and task models
   with the Alembic revision to see how PostgreSQL prevents orphaned tasks.

## Error contracts

The projects router shares VALIDATION_RESPONSE because every operation
validates a body, path or query. Only project item operations add
NOT_FOUND_RESPONSE; delete adds CONFLICT_RESPONSE. Every task operation
can return 404 and 422, so its router groups those responses; only task
update additionally declares 409. The v1 router does not declare errors
globally. Reusable response dictionaries affect OpenAPI, while domain
and request-validation handlers generate the real error envelope.

DELETE returns HTTP 204 with no response body. No auth headers or
rate-limit responses are advertised, because these example routes do
not implement authentication or rate limiting.

## Where to put new code

| Layer | Project | Task |
| --- | --- | --- |
| HTTP | `routers/v1/projects.py` | `routers/v1/tasks.py` |
| Validation and serialization | `schemas/project.py` | `schemas/task.py` |
| Transactions and business rules | `services/project_service.py` | `services/task_service.py` |
| Queries and persistence | `repositories/project_repository.py` | `repositories/task_repository.py` |
| ORM | `models/project.py` | `models/task.py` |
| Domain errors | `exceptions/project_exceptions.py` | `exceptions/task_exceptions.py` |

Paths are relative to `app/`. All business queries and CRUD persistence
live in repositories; services own rules and transactions. The task status
and priority enums live in
`enums/task_status.py` and `enums/task_priority.py`. The model maps them with
`string_enum` from `app/models/types.py`, so the database stores the same
lowercase values as the API (`todo`, `in_progress`, `high`) in VARCHAR columns
checked by `ck_tasks_status` and `ck_tasks_priority`. Reuse a validated schema
when it already represents the inputs. Introduce a DTO when a separate
internal representation would serve a distinct purpose.

## Verify

```bash
uv run --locked pytest -q
bash scripts/test-postgres.sh -v --cov --cov-report=term-missing
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked ty check
```

Read tests/unit/test_task_rules.py for transitions and
tests/unit/test_seed_command.py for the seeder's `main()`.
tests/feature/test_project_validation.py and
tests/feature/test_task_validation.py cover request validation, including
PUT bodies with a missing field. tests/integration/test_projects.py covers
rollback, timestamps, stored enum values and CHECK names, and the seeder's
`run()` inside the test transaction. tests/feature/test_projects_api.py and
tests/feature/test_tasks_api.py are the HTTP examples.
The OpenAPI tests verify the exact response codes for each endpoint, and
main's existing contract tests detect malformed 422 schemas and missing
Dishka injection.
The builders in tests/factories/ return unsaved objects.
The caller decides when to persist them.

Before removing the example, switch away from any database using its revision.
Only on the disposable example database, running
`uv run --locked --env-file .env.crud alembic downgrade -1` while still on
this branch drops both example tables and their data. Stop its container with
`docker compose --env-file .env.crud -p fastapi-crud-example down`.
The separate named volume is retained unless you explicitly remove it.
