# FastAPI Boilerplate

## Project Overview

This repository contains a reusable FastAPI boilerplate designed
for building maintainable, scalable and production-ready REST APIs.

The project follows a layered architecture with clear separation
of concerns, explicit dependencies and consistent development
practices.

Development is incremental. Introduce functionality and dependencies
when there is a concrete requirement for them.

## Technology Stack

- Python 3.14
- FastAPI and Uvicorn
- Pydantic and pydantic-settings
- SQLAlchemy 2 (async) with the psycopg 3 driver and PostgreSQL 18
- Dishka for dependency injection
- Alembic for migrations
- Loguru for logging, not the standard logging module
- uv for dependency and environment management
- Docker Compose for local PostgreSQL and the isolated test suite

Testing and tooling:

- pytest. Mark async tests with `pytest.mark.anyio`. pytest-asyncio is
  not installed.
- httpx2 with asgi-lifespan for async HTTP test clients
  (`from httpx2 import AsyncClient`). The `httpx` package is not installed.
- Ruff for linting and formatting.
- ty for static type checking.
- pytest-cov for application statement and branch coverage.

Refer to pyproject.toml for installed dependencies and versions.

## Development Principles

- Keep implementations simple, readable and maintainable.
- Follow SOLID, DRY, KISS and YAGNI principles pragmatically.
- Prefer explicit behavior over implicit behavior.
- Prefer composition over inheritance where appropriate.
- Avoid premature optimization and unnecessary abstractions.
- Avoid duplicating functionality provided by existing libraries.
- Follow established project conventions.
- Consider maintainability, security and testability when
  making architectural decisions.

## Python Conventions

- Follow PEP 8.
- Use modern Python syntax.
- Use explicit parameter and return type annotations.
- Use absolute imports starting with app for application modules.
- Use snake_case for functions, variables and modules.
- Use PascalCase for classes.
- Use UPPER_CASE for constants.
- Prefer built-in generic types such as list[str] and dict[str, int].
- Prefer T | None over Optional[T].
- Use async/await for asynchronous I/O operations.
- Avoid blocking operations inside asynchronous functions.
- Avoid wildcard imports.
- Avoid mutable default arguments.
- Use descriptive parameters (e.g. `project_service`, `project_write_data`).
- Avoid unnecessary comments and docstrings.
- Document complex business rules and non-obvious decisions.

## Dependency Management

- Use uv exclusively for dependency management.
- Preserve the non-packaged application layout.
- Keep pyproject.toml and uv.lock synchronized.
- Commit uv.lock to version control.
- Use development dependency groups for development-only tools.
- Avoid introducing dependencies for trivial functionality.
- Check existing dependencies before introducing new ones.
- Never manually modify generated lock files.

## Configuration

- Centralize application configuration.
- Keep environment-specific values outside application code.
- Never hardcode credentials, secrets or API keys.
- Maintain .env.example when introducing configuration variables.
- Never commit .env files containing sensitive values.
- Use environment variables for deployment-specific configuration.

## Error Handling

- Raise meaningful and specific exceptions.
- Avoid silently swallowing exceptions.
- Avoid broad exception handling unless justified.
- Preserve exception context when re-raising exceptions.
- Use structured application logging.
- Never expose internal exceptions or stack traces to API clients
  in production.
- Never log passwords, authentication tokens or sensitive data.
- Return a consistent error envelope (code, message, optional field
  errors) via the centralized handlers. See .claude/rules/architecture.md.

## Working With Existing Code

Before implementing changes:

1. Understand the existing implementation and relevant dependencies.
2. Check whether similar functionality already exists.
3. Identify the affected application layers.
4. Consider security, data integrity and backward compatibility.
5. Choose the simplest solution that satisfies the requirements.

When implementing changes:

- Keep changes focused on the requested functionality.
- Avoid unrelated refactoring.
- Preserve existing behavior unless explicitly changing it.
- Reuse existing components where appropriate.
- Add or update relevant automated tests.
- Update documentation when behavior or configuration changes.
- Verify changes using available project tooling.
- Clearly report anything that could not be verified.

## Common Commands

Install project dependencies:

    uv sync

Add a dependency:

    uv add <package>

Add a development dependency:

    uv add --dev <package>

Remove a dependency:

    uv remove <package>

Inspect dependencies:

    uv tree

Run Python commands:

    uv run python <command>

Run the development server. It needs a .env copied from .env.example
with a non-empty DB_PASSWORD (see README.md):

    uv run uvicorn app.main:app --reload --no-access-log

Run the quick test suite. Tests that need PostgreSQL are skipped,
including the online Alembic upgrade and check:

    uv run pytest -v

Run the full suite in disposable, network-isolated Docker containers.
CI runs this suite with coverage enabled. Extra arguments go to pytest.
A separate CI quality job runs Ruff, ty, the quick suite and the
dependency audit. See docs/database-tests.md:

    bash scripts/test-postgres.sh -v

Measure local application coverage:

    uv run --locked pytest --cov --cov-report=term-missing

Generate a local HTML coverage report in htmlcov/:

    uv run --locked pytest --cov --cov-report=html

Run the full suite with coverage, as CI does:

    bash scripts/test-postgres.sh -v --cov --cov-report=term-missing

Coverage is measured for app/ with branches enabled. There is no minimum
threshold yet. Prioritize meaningful tests of business behavior.

Create and apply database migrations. Online commands connect to the
database in the application settings (.env or environment variables),
so confirm the target first. See docs/migrations.md:

    uv run alembic revision --autogenerate -m "<change>"
    uv run alembic upgrade head
    uv run alembic check

Install pre-commit once per clone:

    uv run --locked pre-commit install

Run hooks across tracked files. Review automatic changes before staging:

    uv run --locked pre-commit run --all-files

Type-check the application, tests and migrations:

    uv run --locked ty check

Check code quality:

    uv run ruff check .

Check formatting:

    uv run ruff format --check .

Apply formatting:

    uv run ruff format .

Verify dependency lock consistency:

    uv lock --check

Audit locked runtime and development dependencies for known issues
(requires internet access):

    uv audit --locked

Build and smoke-test the production image:

    docker build --pull --tag fastapi-boilerplate:local .
    bash scripts/test-image.sh fastapi-boilerplate:local

Keep the production image separate from the database test image.
Use locked runtime dependencies only, run as a non-root user and
preserve the read-only filesystem smoke test. Inject settings at
runtime, not build time. Keep Alembic available for explicit
deployment migrations, never automatic API-startup migrations.
The /health endpoint is liveness-only.

CI runs quality, isolated PostgreSQL and production image jobs on
pull requests and pushes to main. Keep all jobs free of real
deployment credentials. Do not suppress audit findings or weaken
database isolation to make CI pass.

## Architecture

Follow the architectural conventions defined in
.claude/rules/architecture.md.

Use Dishka providers for infrastructure and constructor injection for
repositories and services. Inject them into async HTTP endpoints with
`FromDishka` and `DishkaRoute`. Keep transaction ownership in services
and use one session per request.

Keep architectural decisions consistent across the application.
Introduce new layers only when they solve a concrete problem.

## Reference implementation

The `example/crud` branch is a worked Project and Task API covering every
layer. When implementing new functionality, read it without switching
branches, e.g. `git show example/crud:docs/task-management.md` or
`git show example/crud:app/services/task_service.py`, and list its files with
`git ls-tree -r --name-only example/crud app tests`. Follow the patterns, not
the domain. Never merge or cherry-pick the example into main, and never
copy its unauthenticated endpoints. If the example conflicts with
.claude/rules/architecture.md, the rules win.
